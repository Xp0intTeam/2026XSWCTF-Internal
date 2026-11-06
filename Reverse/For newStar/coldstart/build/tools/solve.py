#!/usr/bin/env python3
"""Reference static solve for web/challenge.wasm.

The module keeps the marker, AES-256 key, IV, and sealed ciphertext in one
contiguous table in the wasm data section. Read that table, decrypt with
AES-256-CBC, remove PKCS#7 padding, and print the flag.
"""

from __future__ import annotations

import sys
from pathlib import Path

from challenge_common import (
    CIPHER_LEN,
    FLAG_LEN,
    IV_LEN,
    KEY_LEN,
    MARKER,
    aes_cbc_decrypt,
    aes_cbc_encrypt,
    validate_flag,
)


def read_uleb(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, offset
        shift += 7


def data_segments(wasm: bytes) -> list[bytes]:
    if wasm[:4] != b"\x00asm":
        raise ValueError("not a wasm module")

    segments: list[bytes] = []
    offset = 8
    while offset < len(wasm):
        section_id = wasm[offset]
        offset += 1
        size, offset = read_uleb(wasm, offset)
        payload = wasm[offset : offset + size]
        offset += size
        if section_id != 11:
            continue

        cursor = 0
        count, cursor = read_uleb(payload, cursor)
        for _ in range(count):
            flags, cursor = read_uleb(payload, cursor)
            if flags == 0:
                while payload[cursor] != 0x0B:  # skip the offset expression
                    cursor += 1
                cursor += 1
            elif flags == 2:
                _, cursor = read_uleb(payload, cursor)  # memory index
                while payload[cursor] != 0x0B:
                    cursor += 1
                cursor += 1
            elif flags != 1:
                raise ValueError(f"unsupported data segment flags: {flags}")

            length, cursor = read_uleb(payload, cursor)
            segments.append(payload[cursor : cursor + length])
            cursor += length

    return segments


def extract_secret(wasm: bytes) -> tuple[bytes, bytes, bytes]:
    for segment in data_segments(wasm):
        position = segment.find(MARKER)
        if position >= 0:
            table = segment[position + len(MARKER) :]
            if len(table) < KEY_LEN + IV_LEN + CIPHER_LEN:
                raise ValueError("secret table is truncated")
            key = table[:KEY_LEN]
            iv = table[KEY_LEN : KEY_LEN + IV_LEN]
            ciphertext = table[KEY_LEN + IV_LEN : KEY_LEN + IV_LEN + CIPHER_LEN]
            return key, iv, ciphertext
    raise ValueError(f"marker {MARKER.decode()} not found in wasm data")


def solve(wasm: bytes) -> str:
    key, iv, ciphertext = extract_secret(wasm)
    flag = aes_cbc_decrypt(ciphertext, key, iv)
    validate_flag(flag)

    # Sanity-check the recovered plaintext against the sealed ciphertext.
    if aes_cbc_encrypt(flag, key, iv) != ciphertext:
        raise ValueError("recovered flag does not re-encrypt to the sealed ciphertext")
    return flag.decode("ascii")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "web/challenge.wasm")
    print(solve(path.read_bytes()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
