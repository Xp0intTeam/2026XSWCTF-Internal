#!/usr/bin/env python3
"""pclntab metadata lies for the GoGoGo challenge build.

The Go runtime validates only magic/pad/minLC/ptrSize/textStart in
moduledataverify1. It never reads nfunc, nfiles, or the five offset fields;
those are consumed by external tools (IDA, GoReSym, debug/gosym, ...).

This script can therefore:
  * overwrite the tool-only header fields with lies,
  * scramble the NUL-terminated funcnametab/filetab strings in place
    (NUL bytes preserved, so the runtime's string slicing stays valid),
  * scrub the .gopclntab name string and/or remove its section header,
  * optionally change the pclntab magic AND patch the single compare
    immediate in runtime.moduledataverify1 (0x83 0xfe 0xf1) to match.
    This is a one-byte runtime code patch; use it only for the pinned
    Go 1.25.4 amd64 build, and re-test after any toolchain change.
  * or use --decoy-magic: set the visible magic to any 32-bit value while
    redirecting the runtime load to a hidden 0xfffffff1 copy at
    pcHeader+0x48 (the zero-filled gap before funcnametab). The compare
    instruction stays 0x83 0xfe 0xf1. The only code change is the 2-byte
    load plus replacing a diagnostic store with NOPs.

The runtime-visible table positions are never moved.
"""

import argparse
import struct

SHT_NULL = 0
SHDR_FMT = "<IIQQQQIIQQ"
ALPHABET = b"abcdefghijklmnopqrstuvwxyz"
OLD_MAGIC_BYTES = b"\x83\xfe\xf1"  # cmp $0xfffffff1,%esi
MAGIC_MIN = 0xFFFFFF80             # sign-extended imm8 range
MAGIC_MAX = 0xFFFFFFFF
DECOY_SEQ = b"\x8b\x32\x89\x74\x24\x1c\x83\xfe\xf1"
DECOY_PATCH = b"\x8b\x72\x48\x90\x90\x90"
DECOY_SLOT = 0x48                  # gap between pcHeader fields and funcnametab


def parse_sections(data):
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x3E)[0]

    def raw(i):
        return struct.unpack_from(SHDR_FMT, data, e_shoff + i * e_shentsize)

    shstr = raw(e_shstrndx)[4]

    def name_at(off):
        end = data.index(b"\0", shstr + off)
        return data[shstr + off:end].decode()

    out = []
    for i in range(e_shnum):
        vals = list(raw(i))
        out.append({
            "index": i,
            "name": name_at(vals[0]),
            "name_off": vals[0],
            "header_off": e_shoff + i * e_shentsize,
            "shdr": vals,
        })
    return out, shstr


def find_section(sections, name):
    for sec in sections:
        if sec["name"] == name:
            return sec
    raise SystemExit("section not found: " + name)


def parse_pc_header(data, sec_off):
    magic = struct.unpack_from("<I", data, sec_off)[0]
    if magic != 0xFFFFFFF1:
        raise SystemExit("unsupported pclntab magic %#x" % magic)
    fields = struct.unpack_from("<QQQQQQQQ", data, sec_off + 8)
    names = ["nfunc", "nfiles", "text_start", "funcname_off",
             "cu_off", "filetab_off", "pctab_off", "pcln_off"]
    return dict(zip(names, fields))


def find_func_entry(data, sec_off, hdr, target_name):
    """Return (entryoff, next_entryoff, index) for target_name."""
    ftab = sec_off + hdr["pcln_off"]
    nfunc = hdr["nfunc"]
    for i in range(nfunc):
        entryoff, funcoff = struct.unpack_from("<II", data, ftab + i * 8)
        foff = ftab + funcoff
        _entry2, nameoff = struct.unpack_from("<Ii", data, foff)
        noff = sec_off + hdr["funcname_off"] + nameoff
        if not (0 <= noff < len(data)):
            continue
        zero = data.find(b"\0", noff)
        if zero < 0:
            continue
        try:
            name = data[noff:zero].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if name == target_name:
            next_entryoff = struct.unpack_from("<I", data, ftab + (i + 1) * 8)[0]
            return entryoff, next_entryoff, i
    raise SystemExit("function not found: " + target_name)


def patch_runtime_magic(data, sec_off, hdr, sections, magic):
    """Change pcHeader.magic and the one runtime compare immediate to match.

    Go 1.25.4 amd64 compiles the check as `cmp $0xfffffff1,%esi`
    (83 fe f1), using a sign-extended imm8. Only values whose 8-bit
    sign extension equals the desired 32-bit value are representable.
    """
    if not (MAGIC_MIN <= magic <= MAGIC_MAX):
        raise SystemExit("--magic must be in 0xffffff80..0xffffffff "
                         "(sign-extended imm8 range)")

    entryoff, next_entryoff, index = find_func_entry(
        data, sec_off, hdr, "runtime.moduledataverify1")
    if next_entryoff <= entryoff:
        raise SystemExit("bad function bounds for runtime.moduledataverify1")

    text = find_section(sections, ".text")
    text_addr, text_off, text_size = text["shdr"][3], text["shdr"][4], text["shdr"][5]
    func_file = text_off + (hdr["text_start"] + entryoff - text_addr)
    func_end = func_file + (next_entryoff - entryoff)
    if not (text_off <= func_file < func_end <= text_off + text_size):
        raise SystemExit("moduledataverify1 is outside .text")

    hits = []
    pos = data.find(OLD_MAGIC_BYTES, func_file, func_end)
    while pos != -1:
        hits.append(pos)
        pos = data.find(OLD_MAGIC_BYTES, pos + 1, func_end)
    if len(hits) != 1:
        raise SystemExit("expected exactly one 83 fe f1 in moduledataverify1, "
                         "found %d" % len(hits))
    cmp_pos = hits[0]
    if bytes(data[cmp_pos + 3:cmp_pos + 5]) != b"\x0f\x85":
        raise SystemExit("magic compare is not followed by JNE; refusing to patch")

    data[cmp_pos + 2] = magic & 0xFF
    struct.pack_into("<I", data, sec_off, magic)
    return {
        "mode": "imm8",
        "index": index,
        "entry_va": hdr["text_start"] + entryoff,
        "cmp_va": text_addr + (cmp_pos - text_off),
        "new_magic": magic,
    }


def patch_decoy_magic(data, sec_off, hdr, sections, magic):
    """Set an arbitrary visible magic; runtime reads a hidden f1 copy.

    Original sequence in runtime.moduledataverify1:

        8b 32           mov (%rdx),%esi       ; pcHeader.magic
        89 74 24 1c     mov %esi,0x1c(%rsp)   ; only used by the error print
        83 fe f1        cmp $0xfffffff1,%esi

    Patched sequence:

        8b 72 48        mov 0x48(%rdx),%esi   ; hidden f1 at pcHeader+0x48
        90 90 90        nop x3                ; diagnostic store removed
        83 fe f1        cmp $0xfffffff1,%esi  ; unchanged

    The visible pcHeader.magic at offset 0 can then be any 32-bit value.
    """
    if not (0 <= magic <= 0xFFFFFFFF):
        raise SystemExit("--decoy-magic must be a 32-bit value")
    if magic == 0xFFFFFFF1:
        raise SystemExit("--decoy-magic must differ from 0xfffffff1")

    entryoff, next_entryoff, index = find_func_entry(
        data, sec_off, hdr, "runtime.moduledataverify1")
    if next_entryoff <= entryoff:
        raise SystemExit("bad function bounds for runtime.moduledataverify1")

    text = find_section(sections, ".text")
    text_addr, text_off, text_size = text["shdr"][3], text["shdr"][4], text["shdr"][5]
    func_file = text_off + (hdr["text_start"] + entryoff - text_addr)
    func_end = func_file + (next_entryoff - entryoff)
    if not (text_off <= func_file < func_end <= text_off + text_size):
        raise SystemExit("moduledataverify1 is outside .text")

    hits = []
    pos = data.find(DECOY_SEQ, func_file, func_end)
    while pos != -1:
        hits.append(pos)
        pos = data.find(DECOY_SEQ, pos + 1, func_end)
    if len(hits) != 1:
        raise SystemExit("expected exactly one decoy magic sequence, found %d"
                         % len(hits))
    seq_pos = hits[0]
    if bytes(data[seq_pos + 9:seq_pos + 11]) != b"\x0f\x85":
        raise SystemExit("decoy magic sequence is not followed by JNE")

    slot = DECOY_SLOT
    if hdr["funcname_off"] < slot + 4:
        raise SystemExit("pcHeader has no room for the hidden magic slot")
    if any(data[sec_off + slot:sec_off + slot + 4]):
        raise SystemExit("hidden magic slot is not zero-filled")

    data[seq_pos:seq_pos + 6] = DECOY_PATCH
    struct.pack_into("<I", data, sec_off + slot, 0xFFFFFFF1)
    struct.pack_into("<I", data, sec_off, magic)
    return {
        "mode": "decoy",
        "index": index,
        "entry_va": hdr["text_start"] + entryoff,
        "visible_magic": magic,
        "hidden_off": slot,
    }


def scrub_section_name(data, shstr_off, pcln):
    start = shstr_off + pcln["name_off"]
    raw = b".gopclntab"
    if bytes(data[start:start + len(raw)]) != raw:
        raise SystemExit("unexpected .gopclntab name string")
    data[start:start + len(raw)] = b"\0" * len(raw)


def scramble_range(data, start, end, key):
    """Map every non-NUL byte to a lowercase letter; keep NUL terminators."""
    if not (0 <= start <= end <= len(data)):
        raise SystemExit("bad scramble range")
    for i in range(start, end):
        b = data[i]
        if b == 0:
            continue
        data[i] = ALPHABET[(b * 37 + i * 11 + key) % len(ALPHABET)]


def scramble_main_names(data, start, end, key):
    """Scramble only NUL-terminated strings that start with b'main.'."""
    if not (0 <= start <= end <= len(data)):
        raise SystemExit("bad scramble range")
    pos = start
    while pos < end:
        zero = data.index(0, pos, end)
        if bytes(data[pos:pos + 5]) == b"main.":
            for i in range(pos, zero):
                data[i] = ALPHABET[(data[i] * 37 + i * 11 + key) % len(ALPHABET)]
        pos = zero + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--header-lie", action="store_true",
                    help="overwrite nfunc/nfiles/offsets with bogus values")
    ap.add_argument("--nfunc", type=lambda s: int(s, 0), default=0)
    ap.add_argument("--nfiles", type=lambda s: int(s, 0), default=0)
    ap.add_argument("--offset", type=lambda s: int(s, 0), default=0)
    ap.add_argument("--scramble-names", action="store_true")
    ap.add_argument("--scramble-main-only", action="store_true",
                    help="scramble only main.* names, keep stdlib names")
    ap.add_argument("--scramble-files", action="store_true")
    ap.add_argument("--drop-section", action="store_true",
                    help="zero the .gopclntab section header entry")
    ap.add_argument("--rename-section", default=None,
                    help="rename .gopclntab to this shorter name")
    ap.add_argument("--scrub-section-name", action="store_true",
                    help="zero the .gopclntab string in .shstrtab")
    ap.add_argument("--magic", type=lambda s: int(s, 0), default=None,
                    help="set pclntab magic and patch the runtime compare "
                         "(requires 0xffffff80..0xffffffff)")
    ap.add_argument("--decoy-magic", type=lambda s: int(s, 0), default=None,
                    help="visible full 32-bit magic; runtime reads a hidden "
                         "0xfffffff1 at pcHeader+0x48; compare unchanged")
    ap.add_argument("--scramble-key", type=int, default=0x5A)
    args = ap.parse_args()

    data = bytearray(open(args.input, "rb").read())
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise SystemExit("ELF64 little-endian only")

    sections, shstr_off = parse_sections(data)
    pcln = find_section(sections, ".gopclntab")
    sec_off = pcln["shdr"][4]
    sec_size = pcln["shdr"][5]
    hdr = parse_pc_header(data, sec_off)

    magic_info = None
    if args.magic is not None and args.decoy_magic is not None:
        raise SystemExit("choose --magic or --decoy-magic, not both")
    if args.magic is not None:
        magic_info = patch_runtime_magic(data, sec_off, hdr, sections, args.magic)
    if args.decoy_magic is not None:
        magic_info = patch_decoy_magic(data, sec_off, hdr, sections, args.decoy_magic)

    name_start = sec_off + hdr["funcname_off"]
    name_end = sec_off + hdr["cu_off"]
    file_start = sec_off + hdr["filetab_off"]
    file_end = sec_off + hdr["pctab_off"]

    if args.scramble_names:
        scramble_range(data, name_start, name_end, args.scramble_key)
    if args.scramble_main_only:
        scramble_main_names(data, name_start, name_end, args.scramble_key)
    if args.scramble_files:
        scramble_range(data, file_start, file_end, args.scramble_key)

    if args.header_lie:
        struct.pack_into("<Q", data, sec_off + 8, args.nfunc & 0xFFFFFFFFFFFFFFFF)
        struct.pack_into("<Q", data, sec_off + 16, args.nfiles & 0xFFFFFFFFFFFFFFFF)
        for pos in (32, 40, 48, 56, 64):
            struct.pack_into("<Q", data, sec_off + pos, args.offset & 0xFFFFFFFFFFFFFFFF)

    if args.rename_section and args.scrub_section_name:
        raise SystemExit("choose --rename-section or --scrub-section-name, not both")

    if args.rename_section:
        new = args.rename_section.encode()
        if len(new) > len(".gopclntab"):
            raise SystemExit("new section name is too long")
        start = shstr_off + pcln["name_off"]
        data[start:start + len(".gopclntab")] = new + b"\0" * (len(".gopclntab") - len(new))

    if args.scrub_section_name:
        scrub_section_name(data, shstr_off, pcln)

    if args.drop_section:
        hdr_off = pcln["header_off"]
        data[hdr_off:hdr_off + 64] = b"\0" * 64

    open(args.output, "wb").write(data)
    print("wrote", args.output)
    print("  header lie:", args.header_lie,
          "nfunc=%#x nfiles=%#x offset=%#x" % (args.nfunc, args.nfiles, args.offset))
    print("  scramble names:", args.scramble_names,
          "files:", args.scramble_files)
    print("  drop section:", args.drop_section,
          "rename:", args.rename_section,
          "scrub name:", args.scrub_section_name)
    print("  pclntab off=%#x size=%#x nfunc=%d" % (sec_off, sec_size, hdr["nfunc"]))
    if magic_info:
        if magic_info["mode"] == "decoy":
            print("  decoy magic: %#x (visible); hidden f1 at pclntab+%#x; "
                  "compare instruction unchanged"
                  % (magic_info["visible_magic"], magic_info["hidden_off"]))
        else:
            print("  magic: %#x; runtime.moduledataverify1 cmp at %#x patched"
                  % (magic_info["new_magic"], magic_info["cmp_va"]))


if __name__ == "__main__":
    main()
