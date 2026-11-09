#!/usr/bin/env python3
"""Sanitize an ELF core in place before packaging it.

JIT-only mode:
- Zero file-backed pages (library/CDS code).
- Zero writable class-space/metaspace/high anonymous mappings, leaving the
  executable JIT code cache intact.
- Keep thread stacks (located from NT_PRSTATUS RSPs); their saved return
  addresses anchor the JIT-compiled client code.
- Redact class files, the masked self-JAR, and raw PKCS#12/ZIP blobs.

The Java heap keeps the seed arrays and the masked PKCS#12.  The only program
copy left in the artifact is the JIT-compiled code, reachable from the stacks.
"""

from __future__ import annotations

import hashlib
import mmap
import struct
import sys

NT_FILE = 0x46494C45
PFX_PREFIX = b"\x30\x82"
PFX_OID = b"\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x07\x01"
ZIP_LOCAL = b"PK\x03\x04"
ZIP_EOCD = b"PK\x05\x06"
CLASS_MAGIC = b"\xca\xfe\xba\xbe"

# Keep in sync with VaultClient/gen_certs/solve.
KEY_SEED = [
    0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
    0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A,
]
KEY_SALT = bytes([
    0x8C, 0x41, 0xF2, 0x19, 0x6B, 0xD4, 0x03, 0x77,
    0x2E, 0xA9, 0x55, 0xCE, 0x10, 0x93, 0x64, 0x08,
])

# Class space is the low 0xfe.... region.  Metaspace, classloader data, thread
# stacks and other anonymous high mappings move with ASLR anywhere in the
# canonical high range, so cover all of it.  Executable mappings (the JIT code
# cache) are skipped, and the low Java heap (0xfd....) is deliberately kept.
CLASS_SPACE_LO = 0x00000000FE000000
CLASS_SPACE_HI = 0x0000000100000000
META_LO = 0x00007F0000000000
META_HI = 0x0000800000000000


def derive_material(domain: int) -> bytes:
    material = bytearray()
    for value in KEY_SEED:
        material.append((value ^ 0x5A) & 0xFF)
        material.append((value >> 8) & 0xFF)
    material.extend(KEY_SALT)
    base = hashlib.sha256(material).digest()
    return hashlib.sha256(base + bytes([domain])).digest()


def derive_tagged(domain: int, tag: int) -> bytes:
    return hashlib.sha256(derive_material(domain) + bytes([tag])).digest()


NT_PRSTATUS = 1
# x86-64 elf_prstatus: pr_reg at 0x70, user_regs_struct.rsp is entry 19.
PRSTATUS_REG_OFFSET = 0x70
PRSTATUS_RSP_OFFSET = PRSTATUS_REG_OFFSET + 19 * 8
PRSTATUS_MIN_SIZE = PRSTATUS_RSP_OFFSET + 8


def stack_segments(core_file, note_offset: int, note_size: int,
                   loads: list[tuple[int, int, int, int]]) -> set[int]:
    """Return indices of PT_LOAD mappings that hold a thread stack (RSP)."""
    core_file.seek(note_offset)
    notes = core_file.read(note_size)
    stacks: set[int] = set()
    position = 0
    while position + 12 <= len(notes):
        name_size, desc_size, note_type = struct.unpack_from("<III", notes, position)
        position += 12
        position = (position + name_size + 3) & ~3
        desc = notes[position:position + desc_size]
        position = (position + desc_size + 3) & ~3
        if note_type != NT_PRSTATUS or desc_size < PRSTATUS_MIN_SIZE:
            continue
        rsp = struct.unpack_from("<Q", desc, PRSTATUS_RSP_OFFSET)[0]
        for index, (p_offset, p_vaddr, p_filesz, _p_flags) in enumerate(loads):
            if p_vaddr <= rsp < p_vaddr + p_filesz:
                stacks.add(index)
                break
    return stacks


def file_ranges(core_file, note_offset: int, note_size: int) -> list[tuple[int, int]]:
    core_file.seek(note_offset)
    notes = core_file.read(note_size)
    position = 0
    while position + 12 <= len(notes):
        name_size, desc_size, note_type = struct.unpack_from("<III", notes, position)
        position += 12
        position = (position + name_size + 3) & ~3
        desc = notes[position:position + desc_size]
        position = (position + desc_size + 3) & ~3
        if note_type == NT_FILE:
            count, _page_size = struct.unpack_from("<QQ", desc, 0)
            ranges = []
            for index in range(count):
                start, end, _file_offset = struct.unpack_from("<QQQ", desc, 16 + index * 24)
                ranges.append((start, end))
            return ranges
    return []


def zero_metadata(core_file, loads, file_ranges_, stacks) -> int:
    """Zero writable metadata; keep executable JIT code and thread stacks."""
    zero_page = b"\0" * (1 << 20)
    total = 0
    for index, (p_offset, p_vaddr, p_filesz, p_flags) in enumerate(loads):
        if p_filesz == 0 or not (p_flags & 2) or (p_flags & 1):
            continue
        if index in stacks:
            continue
        if not ((CLASS_SPACE_LO <= p_vaddr < CLASS_SPACE_HI)
                or (META_LO <= p_vaddr < META_HI)):
            continue
        segment_end = p_vaddr + p_filesz
        if any(max(p_vaddr, start) < min(segment_end, end) for start, end in file_ranges_):
            continue
        core_file.seek(p_offset)
        remaining = p_filesz
        while remaining:
            chunk = min(remaining, len(zero_page))
            core_file.write(zero_page[:chunk])
            remaining -= chunk
        total += p_filesz
    return total


def redact_pfx(core_file) -> int:
    """Zero complete PKCS#12 PFX structures found in the core."""
    core_file.flush()
    redacted = 0
    with mmap.mmap(core_file.fileno(), 0) as data:
        position = 0
        while True:
            position = data.find(PFX_PREFIX, position)
            if position < 0:
                break
            if position + 22 <= len(data):
                if (
                    data[position + 4:position + 7] == b"\x02\x01\x03"
                    and data[position + 7:position + 9] == b"\x30\x82"
                    and data[position + 11:position + 22] == PFX_OID
                ):
                    length = 4 + ((data[position + 2] << 8) | data[position + 3])
                    if 256 <= length <= 1_000_000 and position + length <= len(data):
                        data[position:position + length] = b"\0" * length
                        redacted += 1
                        position += length
                        continue
            position += 2
        data.flush()
    return redacted


def redact_zip(core_file) -> int:
    """Zero complete raw ZIP archives in the core."""
    core_file.flush()
    redacted = 0
    with mmap.mmap(core_file.fileno(), 0) as data:
        position = 0
        while True:
            position = data.find(ZIP_LOCAL, position)
            if position < 0:
                break
            eocd = data.find(ZIP_EOCD, position, position + 2_000_000)
            if eocd >= 0 and eocd + 22 <= len(data):
                comment = data[eocd + 20] | (data[eocd + 21] << 8)
                end = eocd + 22 + comment
                if end <= len(data):
                    data[position:end] = b"\0" * (end - position)
                    redacted += 1
                    position = end
                    continue
            position += 4
        data.flush()
    return redacted


def class_length(data, start: int) -> int:
    """Return the length of a class file at start, or 0 if malformed."""
    try:
        if data[start:start + 4] != CLASS_MAGIC:
            return 0
        position = start + 8
        cp_count = struct.unpack_from(">H", data, position)[0]
        position += 2
        index = 1
        while index < cp_count:
            tag = data[position]
            position += 1
            if tag == 1:
                size = struct.unpack_from(">H", data, position)[0]
                position += 2 + size
            elif tag in (3, 4):
                position += 4
            elif tag in (5, 6):
                position += 8
                index += 1
            elif tag in (7, 8, 16, 19, 20):
                position += 2
            elif tag in (9, 10, 11, 12, 17, 18):
                position += 4
            elif tag == 15:
                position += 3
            else:
                return 0
            index += 1
        position += 6  # access flags, this, super
        interfaces = struct.unpack_from(">H", data, position)[0]
        position += 2 + 2 * interfaces
        for _ in range(2):  # fields, methods
            count = struct.unpack_from(">H", data, position)[0]
            position += 2
            for _ in range(count):
                position += 6
                attributes = struct.unpack_from(">H", data, position)[0]
                position += 2
                for _ in range(attributes):
                    size = struct.unpack_from(">I", data, position + 2)[0]
                    position += 6 + size
        attributes = struct.unpack_from(">H", data, position)[0]
        position += 2
        for _ in range(attributes):
            size = struct.unpack_from(">I", data, position + 2)[0]
            position += 6 + size
        length = position - start
        return length if 32 <= length <= 10_000_000 else 0
    except (IndexError, struct.error):
        return 0


def redact_class_files(core_file) -> int:
    """Zero complete Java class files in the core."""
    core_file.flush()
    redacted = 0
    with mmap.mmap(core_file.fileno(), 0) as data:
        position = 0
        while True:
            position = data.find(CLASS_MAGIC, position)
            if position < 0:
                break
            length = class_length(data, position)
            if length and position + length <= len(data):
                data[position:position + length] = b"\0" * length
                redacted += 1
                position += length
                continue
            position += 4
        data.flush()
    return redacted


def redact_masked_jar(core_file) -> int:
    """Zero the masked self-JAR (the non-JIT program copy)."""
    mask = derive_tagged(2, 0x4A)
    needle = bytes([0x50 ^ mask[0], 0x4B ^ mask[1], 0x03 ^ mask[2], 0x04 ^ mask[3]])
    core_file.flush()
    redacted = 0
    with mmap.mmap(core_file.fileno(), 0) as data:
        position = 0
        while True:
            position = data.find(needle, position)
            if position < 0:
                break
            window_length = min(1 << 16, len(data) - position)
            window = bytes(data[position + i] ^ mask[i % len(mask)]
                           for i in range(window_length))
            eocd = window.find(ZIP_EOCD)
            if eocd >= 0 and eocd + 22 <= len(window):
                comment = struct.unpack_from("<H", window, eocd + 20)[0]
                end = eocd + 22 + comment
                if 22 <= end <= window_length:
                    data[position:position + end] = b"\0" * end
                    redacted += 1
                    position += end
                    continue
            position += 1
        data.flush()
    return redacted


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: sanitize_core.py CORE", file=sys.stderr)
        return 2

    path = sys.argv[1]
    with open(path, "r+b") as core:
        header = core.read(64)
        if header[:4] != b"\x7fELF" or header[4] != 2 or header[5] != 1:
            print("sanitize: not a 64-bit little-endian ELF core", file=sys.stderr)
            return 1

        ph_offset = struct.unpack_from("<Q", header, 0x20)[0]
        ph_size = struct.unpack_from("<H", header, 0x36)[0]
        ph_count = struct.unpack_from("<H", header, 0x38)[0]
        core.seek(ph_offset)
        phdrs = core.read(ph_size * ph_count)

        loads: list[tuple[int, int, int, int]] = []
        note: tuple[int, int] | None = None
        for index in range(ph_count):
            p_type, p_flags, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _align = (
                struct.unpack_from("<IIQQQQQQ", phdrs, index * ph_size)
            )
            if p_type == 1 and p_filesz:
                loads.append((p_offset, p_vaddr, p_filesz, p_flags))
            elif p_type == 4 and note is None:
                note = (p_offset, p_filesz)

        if note is None:
            print("sanitize: no note segment", file=sys.stderr)
            return 1

        ranges = file_ranges(core, *note)
        zero_page = b"\0" * (1 << 20)
        zeroed = 0
        for p_offset, p_vaddr, p_filesz, _p_flags in loads:
            segment_end = p_vaddr + p_filesz
            for start, end in ranges:
                lo = max(p_vaddr, start)
                hi = min(segment_end, end)
                if hi <= lo:
                    continue
                core.seek(p_offset + (lo - p_vaddr))
                remaining = hi - lo
                while remaining:
                    chunk = min(remaining, len(zero_page))
                    core.write(zero_page[:chunk])
                    remaining -= chunk
                zeroed += hi - lo

        stacks = stack_segments(core, *note, loads)
        metadata_zeroed = zero_metadata(core, loads, ranges, stacks)
        redacted_pfx = redact_pfx(core)
        redacted_zip = redact_zip(core)
        redacted_class = redact_class_files(core)
        redacted_mjar = redact_masked_jar(core)

    print(f"[sanitize] zeroed {zeroed / 1048576:.1f} MB of file-backed core pages")
    print(f"[sanitize] kept {len(stacks)} thread stack mapping(s)")
    print(f"[sanitize] zeroed {metadata_zeroed / 1048576:.1f} MB of metadata mappings")
    print(f"[sanitize] redacted {redacted_pfx} raw PKCS#12 blob(s)")
    print(f"[sanitize] redacted {redacted_zip} raw JAR/ZIP blob(s)")
    print(f"[sanitize] redacted {redacted_class} Java class file(s)")
    print(f"[sanitize] redacted {redacted_mjar} masked self-JAR(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
