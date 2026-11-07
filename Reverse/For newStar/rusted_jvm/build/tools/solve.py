#!/usr/bin/env python3
"""Solve an optimized-jvm (rusted_jvm) handout.

The generated class materialises four *masked* arrays in its verify method:

  * 16-byte ChaCha constant, 32-byte key, 8-byte nonce, 64-byte ciphertext;
  * small arrays are written with ``bastore``; larger ones go through
    ``org.rustlang.runtime.MemoryBytes.fillConstant`` from modified-UTF-8
    string constants (one Java char per byte).

The program derives pad0/pad1 from a 64-byte seed with a six-round ARX
schedule, XORs the masked arrays with those pads at runtime, and the ciphertext
word is additionally XORed with the key. This script parses the class file,
rebuilds the masked arrays, undoes the mask, and decrypts the ciphertext with
the challenge's custom-constant ChaCha20 using the original (64-bit counter,
8-byte nonce) layout.

Usage (from the package root):
    python3 build/tools/solve.py player/attachment.zip
    python3 build/tools/solve.py path/to/challenge.jar
    python3 build/tools/solve.py path/to/rusted_jvm.class
"""

from __future__ import annotations

import argparse
import io
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chacha20 import chacha20_xor  # noqa: E402
from challenge_common import expand  # noqa: E402

BYTE_ARRAY = 8  # JVM atype for newarray byte

# Opcodes with a fixed size (number of bytes including the opcode).
FIXED_LENGTHS = {op: 1 for op in range(0x00, 0xCA)}
for op in (0x10, 0x12, 0x15, 0x16, 0x17, 0x18, 0x19, 0x36, 0x37, 0x38,
           0x39, 0x3A, 0xA9, 0xBC):
    FIXED_LENGTHS[op] = 2
for op in (0x11, 0x13, 0x14, 0x84, 0x99, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E,
           0x9F, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8,
           0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xBB, 0xBD, 0xC0,
           0xC1, 0xC6, 0xC7):
    FIXED_LENGTHS[op] = 3
for op in (0xB9, 0xBA, 0xC8, 0xC9):
    FIXED_LENGTHS[op] = 5
FIXED_LENGTHS[0xC5] = 4
FIXED_LENGTHS[0xAA] = 0  # variable: tableswitch
FIXED_LENGTHS[0xAB] = 0  # variable: lookupswitch
FIXED_LENGTHS[0xC4] = 0  # variable: wide


def u1(data: bytes, offset: int) -> int:
    return data[offset]


def u2(data: bytes, offset: int) -> int:
    return (data[offset] << 8) | data[offset + 1]


def u4(data: bytes, offset: int) -> int:
    return struct.unpack_from(">I", data, offset)[0]


def decode_modified_utf8(data: bytes) -> str:
    """Decode a CONSTANT_Utf8 payload into a string of UTF-16 code units."""
    units: list[int] = []
    index = 0
    while index < len(data):
        byte = data[index]
        if byte == 0:
            units.append(0)
            index += 1
        elif byte < 0x80:
            units.append(byte)
            index += 1
        elif byte & 0xE0 == 0xC0:
            units.append(((byte & 0x1F) << 6) | (data[index + 1] & 0x3F))
            index += 2
        elif byte & 0xF0 == 0xE0:
            units.append(
                ((byte & 0x0F) << 12)
                | ((data[index + 1] & 0x3F) << 6)
                | (data[index + 2] & 0x3F)
            )
            index += 3
        else:
            raise ValueError(f"bad modified UTF-8 byte 0x{byte:02x}")
    return "".join(chr(unit) for unit in units)


class ClassFile:
    def __init__(self, data: bytes) -> None:
        self.data = data
        if data[:4] != b"\xca\xfe\xba\xbe":
            raise ValueError("not a class file")
        self.pool = self._parse_pool()
        self.this_class = self.class_name(u2(data, self._pool_end + 2))
        offset = self._pool_end
        offset += 6  # access_flags, this_class, super_class
        interfaces = u2(data, offset)
        offset += 2 + 2 * interfaces
        offset = self._skip_members(offset)  # fields
        self.methods = self._parse_methods(offset)

    def _parse_pool(self) -> list[dict | None]:
        data = self.data
        count = u2(data, 8)
        pool: list[dict | None] = [None] * count
        offset = 10
        index = 1
        while index < count:
            tag = u1(data, offset)
            offset += 1
            if tag == 1:
                length = u2(data, offset)
                offset += 2
                raw = data[offset : offset + length]
                offset += length
                pool[index] = {"tag": tag, "text": decode_modified_utf8(raw)}
            elif tag in (3, 4):
                pool[index] = {
                    "tag": tag,
                    "value": struct.unpack_from(">i" if tag == 3 else ">f", data, offset)[0],
                }
                offset += 4
            elif tag in (5, 6):
                value = struct.unpack_from(">q" if tag == 5 else ">d", data, offset)[0]
                pool[index] = {"tag": tag, "value": value}
                index += 1
                offset += 8
            elif tag in (7, 8, 16, 19, 20):
                pool[index] = {"tag": tag, "index": u2(data, offset)}
                offset += 2
            elif tag in (9, 10, 11, 12, 17, 18):
                pool[index] = {
                    "tag": tag,
                    "first": u2(data, offset),
                    "second": u2(data, offset + 2),
                }
                offset += 4
            elif tag == 15:
                pool[index] = {
                    "tag": tag,
                    "kind": u1(data, offset),
                    "index": u2(data, offset + 1),
                }
                offset += 3
            else:
                raise ValueError(f"unknown constant pool tag {tag}")
            index += 1
        self._pool_end = offset
        return pool

    def utf8(self, index: int) -> str:
        entry = self.pool[index]
        if entry is None or entry["tag"] != 1:
            raise ValueError(f"constant {index} is not Utf8")
        return entry["text"]

    def string(self, index: int) -> str:
        entry = self.pool[index]
        if entry is None or entry["tag"] != 8:
            raise ValueError(f"constant {index} is not a String")
        return self.utf8(entry["index"])

    def class_name(self, index: int) -> str:
        entry = self.pool[index]
        return self.utf8(entry["index"])

    def _skip_attributes(self, offset: int) -> int:
        count = u2(self.data, offset)
        offset += 2
        for _ in range(count):
            offset += 6 + u4(self.data, offset + 2)
        return offset

    def _skip_members(self, offset: int) -> int:
        count = u2(self.data, offset)
        offset += 2
        for _ in range(count):
            offset += 6
            offset = self._skip_attributes(offset)
        return offset

    def _parse_methods(self, offset: int) -> list[dict]:
        data = self.data
        count = u2(data, offset)
        offset += 2
        methods: list[dict] = []
        for _ in range(count):
            name = self.utf8(u2(data, offset + 2))
            descriptor = self.utf8(u2(data, offset + 4))
            offset += 6
            attributes = u2(data, offset)
            offset += 2
            code = None
            for _ in range(attributes):
                attr_name = self.utf8(u2(data, offset))
                attr_length = u4(data, offset + 2)
                body = offset + 6
                if attr_name == "Code":
                    code_length = u4(data, body + 4)
                    code = data[body + 8 : body + 8 + code_length]
                offset = body + attr_length
            methods.append(
                {"name": name, "descriptor": descriptor, "code": code}
            )
        return methods


def _signed(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (value & (sign - 1)) - (value & sign)


def decode_instruction(code: bytes, pc: int) -> tuple[int, int, dict]:
    """Return (opcode, length, detail) for the instruction at pc."""
    opcode = code[pc]
    if opcode == 0xAA:  # tableswitch
        padding = (4 - ((pc + 1) % 4)) % 4
        base = pc + 1 + padding
        default = _signed(u4(code, base), 32)
        low = _signed(u4(code, base + 4), 32)
        high = _signed(u4(code, base + 8), 32)
        length = 1 + padding + 12 + 4 * (high - low + 1)
        return opcode, length, {"default": default}
    if opcode == 0xAB:  # lookupswitch
        padding = (4 - ((pc + 1) % 4)) % 4
        base = pc + 1 + padding
        count = u4(code, base + 4)
        length = 1 + padding + 8 + 8 * count
        return opcode, length, {"default": _signed(u4(code, base), 32)}
    if opcode == 0xC4:  # wide
        widened = code[pc + 1]
        length = 6 if widened == 0x84 else 4
        return opcode, length, {"widened": widened}
    length = FIXED_LENGTHS.get(opcode, 0)
    if not length:
        raise ValueError(f"unsupported opcode 0x{opcode:02x} at {pc}")
    return opcode, length, {}


def _push_value(code: bytes, pc: int, cf: ClassFile) -> int | str | None:
    """Return the constant pushed by a const/ldc instruction, else None."""
    opcode = code[pc]
    if 0x02 <= opcode <= 0x08:
        return opcode - 0x03  # iconst_m1..iconst_5
    if opcode == 0x10:
        return _signed(code[pc + 1], 8)
    if opcode == 0x11:
        return _signed(u2(code, pc + 1), 16)
    if opcode in (0x12, 0x13):
        index = code[pc + 1] if opcode == 0x12 else u2(code, pc + 1)
        entry = cf.pool[index]
        if entry["tag"] == 3:
            return entry["value"]
        if entry["tag"] == 8:
            return cf.string(index)
    return None


def extract_byte_arrays(cf: ClassFile, code: bytes) -> list[bytes]:
    """Extract byte arrays initialized inline in a method body."""
    arrays: list[bytes] = []
    pc = 0
    previous_pc = None
    while pc < len(code):
        opcode, length, _ = decode_instruction(code, pc)
        if opcode == 0xBC and code[pc + 1] == BYTE_ARRAY:
            size = _push_value(code, previous_pc, cf) if previous_pc is not None else None
            if not isinstance(size, int) or size < 0:
                raise ValueError(f"cannot determine array size at {pc}")
            data = bytearray(size)
            stack: list[object] = ["array"]
            cursor = pc + length
            while cursor < len(code):
                sub_op, sub_len, sub_detail = decode_instruction(code, cursor)
                if sub_op == 0x59:  # dup
                    stack.append(stack[-1])
                elif 0x02 <= sub_op <= 0x08 or sub_op in (0x10, 0x11, 0x12, 0x13):
                    value = _push_value(code, cursor, cf)
                    stack.append(("int", value) if isinstance(value, int) else ("str", value))
                elif sub_op == 0x54:  # bastore
                    value = stack.pop() if stack else None
                    index = stack.pop() if stack else None
                    array = stack.pop() if stack else None
                    if (
                        array == "array"
                        and isinstance(index, tuple)
                        and isinstance(value, tuple)
                        and index[1] is not None
                        and value[1] is not None
                    ):
                        data[int(index[1]) % len(data)] = int(value[1]) & 0xFF
                elif sub_op == 0xB8:  # invokestatic
                    ref = cf.pool[u2(code, cursor + 1)]
                    method = cf.pool[ref["second"]]
                    name = cf.utf8(method["first"])
                    if name != "fillConstant":
                        break
                    text = stack.pop()[1] if stack else None
                    offset = stack.pop()[1] if stack else None
                    stack.pop() if stack else None
                    if isinstance(text, str) and isinstance(offset, int):
                        for i, char in enumerate(text):
                            data[(offset + i) % len(data)] = ord(char) & 0xFF
                else:
                    break
                cursor += sub_len
            arrays.append(bytes(data))
        previous_pc = pc
        pc += length
    return arrays


def find_main_class(archive: zipfile.ZipFile) -> bytes:
    names = set(archive.namelist())
    if "META-INF/MANIFEST.MF" in names:
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
        for line in manifest.splitlines():
            if line.startswith("Main-Class:"):
                class_name = line.split(":", 1)[1].strip().replace(".", "/") + ".class"
                if class_name in names:
                    return archive.read(class_name)
    return b""


RUNTIME_PREFIXES = (
    "org/rustlang/",
    "compiler_builtins/",
    "hashbrown/",
    "rustc_demangle/",
    "std_detect/",
    "panic_unwind/",
)
RUNTIME_CLASSES = {"RustcCodegenJVMIntrinsics.class"}

REQUIRED_SIZES = {16, 32, 8, 64}


def _is_business_class(name: str) -> bool:
    if not name.endswith(".class"):
        return False
    if name.startswith(RUNTIME_PREFIXES) or name in RUNTIME_CLASSES:
        return False
    return True


def load_candidate_classes_bytes(
    data: bytes, label: str
) -> list[tuple[str, bytes]]:
    if data[:4] == b"\xca\xfe\xba\xbe":
        return [(label, data)]
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if any(_is_business_class(name) for name in names):
                return [
                    (name, archive.read(name))
                    for name in names
                    if _is_business_class(name)
                ]
            # The player zip contains an extensionless inner jar.
            for name in names:
                if name.endswith("/"):
                    continue
                inner = archive.read(name)
                if inner[:4] in (b"PK\x03\x04", b"\xca\xfe\xba\xbe"):
                    try:
                        return load_candidate_classes_bytes(inner, name)
                    except SystemExit:
                        continue
    raise SystemExit(f"error: cannot find class files in {label}")


def load_candidate_classes(path: Path) -> list[tuple[str, bytes]]:
    if path.is_dir():
        return [
            (str(candidate.relative_to(path)), candidate.read_bytes())
            for candidate in sorted(path.rglob("*.class"))
            if _is_business_class(candidate.relative_to(path).as_posix())
        ]
    return load_candidate_classes_bytes(path.read_bytes(), str(path))


def _arrays_if_complete(cf: ClassFile, code: bytes) -> list[bytes] | None:
    arrays = extract_byte_arrays(cf, code)
    sizes = {len(array) for array in arrays}
    if REQUIRED_SIZES <= sizes:
        return arrays
    return None


def find_arrays(cf: ClassFile) -> list[bytes]:
    """Find the method that materialises the four masked arrays.

    The backend may emit overloaded methods sharing a name, so iterate the full
    method table rather than looking up a single name.
    """
    preferred = [method for method in cf.methods if method["name"] in ("v", "check")]
    rest = [
        method
        for method in cf.methods
        if method["name"] not in ("v", "check", "main")
    ]
    for method in preferred + rest:
        if method["code"] is None:
            continue
        try:
            arrays = _arrays_if_complete(cf, method["code"])
        except (ValueError, IndexError):
            continue
        if arrays is not None:
            return arrays
    raise SystemExit("error: could not find the byte arrays in the class")


def _valid_flag(flag: bytes) -> bool:
    return (
        len(flag) == 64
        and flag.startswith(b"flag{")
        and flag.endswith(b"}")
        and all(0x20 <= byte <= 0x7E for byte in flag)
    )


def recover(arrays: list[bytes]) -> bytes:
    by_size: dict[int, list[bytes]] = {}
    for array in arrays:
        by_size.setdefault(len(array), []).append(array)

    # The 64-byte arrays are the masked target and the (possibly repeated)
    # ARX seed. Try both roles; the wrong assignment fails the flag check.
    for target in by_size[64]:
        for seed in by_size[64]:
            if seed is target:
                continue
            p0 = expand(seed, 0)
            p1 = expand(seed, 1)
            constant = bytes(
                by_size[16][0][i] ^ p0[i] for i in range(16)
            )
            key = bytes(by_size[32][0][i] ^ p0[16 + i] for i in range(32))
            nonce = bytes(by_size[8][0][i] ^ p0[48 + i] for i in range(8))
            ciphertext = bytes(
                target[i] ^ p1[i] ^ key[i % 32] for i in range(64)
            )
            flag = chacha20_xor(
                ciphertext, key, nonce, constant, 0, legacy=True
            )
            if _valid_flag(flag):
                return flag
    raise SystemExit("error: could not recover the flag from the arrays")


def solve(class_data: bytes) -> bytes:
    """Solve a single class that already contains the masked arrays."""
    cf = ClassFile(class_data)
    return recover(find_arrays(cf))


def solve_artifact(path: Path) -> bytes:
    last_error: object = None
    for _name, data in load_candidate_classes(path):
        try:
            cf = ClassFile(data)
            arrays = find_arrays(cf)
        except (SystemExit, ValueError, IndexError) as error:
            last_error = error
            continue
        try:
            return recover(arrays)
        except SystemExit as error:
            last_error = error
            continue
    raise SystemExit(f"error: could not solve {path} ({last_error})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "artifact", type=Path, help="jar, class, directory, or player zip"
    )
    args = parser.parse_args()
    if not args.artifact.exists():
        parser.error(f"{args.artifact} does not exist")
    print(solve_artifact(args.artifact).decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
