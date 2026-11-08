#!/usr/bin/env python3
"""Generate SM4 (custom S-box) constants.

The constants are deterministic for a given seed. The script writes:

  src/constants.go                     Go tables used by the challenge

The final flag body is supplied on the command line and is never written to
any generated file. Run from anywhere:

  python scripts/gen_constants.py --body '...32 printable chars...'
"""

import argparse
import hashlib
import struct
from pathlib import Path

MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF
DEFAULT_SEED = 0x4E616D656C657373  # fixed generator seed


def rol32(x, r):
    return ((x << r) | (x >> (32 - r))) & MASK32


class SplitMix64:
    def __init__(self, seed):
        self.state = seed & MASK64

    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return (z ^ (z >> 31)) & MASK64

    def word(self):
        return self.next() & MASK32

    def byte(self):
        return self.next() & 0xFF


def gen_sbox(rng):
    values = list(range(256))
    for i in range(255, 0, -1):
        j = rng.next() % (i + 1)
        values[i], values[j] = values[j], values[i]
    return bytes(values)


def s4(x, sbox):
    return (
        (sbox[(x >> 24) & 0xFF] << 24)
        | (sbox[(x >> 16) & 0xFF] << 16)
        | (sbox[(x >> 8) & 0xFF] << 8)
        | sbox[x & 0xFF]
    )


def l_mix(x):
    return x ^ rol32(x, 2) ^ rol32(x, 10) ^ rol32(x, 18) ^ rol32(x, 24)


def l_key_mix(x):
    return x ^ rol32(x, 13) ^ rol32(x, 23)


def t_round(x, sbox):
    return l_mix(s4(x, sbox))


def t_key(x, sbox):
    return l_key_mix(s4(x, sbox))


def key_schedule(mk, fk, ck, sbox):
    k = [mk[i] ^ fk[i] for i in range(4)] + [0] * 32
    rk = []
    for i in range(32):
        value = k[i] ^ t_key(k[i + 1] ^ k[i + 2] ^ k[i + 3] ^ ck[i], sbox)
        rk.append(value)
        k[i + 4] = value
    return rk


def crypt_words(words, rk, sbox):
    x = list(words) + [0] * 32
    for i in range(32):
        x[i + 4] = x[i] ^ t_round(x[i + 1] ^ x[i + 2] ^ x[i + 3] ^ rk[i], sbox)
    return [x[35], x[34], x[33], x[32]]


def encrypt_block(block, rk, sbox):
    words = list(struct.unpack(">4I", block))
    return struct.pack(">4I", *crypt_words(words, rk, sbox))


def decrypt_block(block, rk, sbox):
    words = list(struct.unpack(">4I", block))
    return struct.pack(">4I", *crypt_words(words, list(reversed(rk)), sbox))


def xor_bytes(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def encrypt_mode(body, rk, sbox, iv):
    p0, p1 = body[:16], body[16:]
    c0 = encrypt_block(xor_bytes(p0, iv), rk, sbox)
    c1 = encrypt_block(xor_bytes(p1, c0), rk, sbox)
    return c0 + c1


def decrypt_mode(ciphertext, rk, sbox, iv):
    c0, c1 = ciphertext[:16], ciphertext[16:]
    p0 = xor_bytes(decrypt_block(c0, rk, sbox), iv)
    p1 = xor_bytes(decrypt_block(c1, rk, sbox), c0)
    return p0 + p1


def fmt_go_bytes(name, data):
    lines = [f"var {name} = [256]byte{{"]
    for i in range(0, len(data), 16):
        chunk = ", ".join(f"0x{b:02x}" for b in data[i:i + 16])
        lines.append(f"\t{chunk},")
    lines.append("}")
    return "\n".join(lines)


def fmt_go_u32(name, values):
    lines = [f"var {name} = [{len(values)}]uint32{{"]
    for i in range(0, len(values), 8):
        chunk = ", ".join(f"0x{v:08x}" for v in values[i:i + 8])
        lines.append(f"\t{chunk},")
    lines.append("}")
    return "\n".join(lines)


def fmt_go_hex_bytes(name, data):
    lines = [f"var {name} = [{len(data)}]byte{{"]
    for i in range(0, len(data), 16):
        chunk = ", ".join(f"0x{b:02x}" for b in data[i:i + 16])
        lines.append(f"\t{chunk},")
    lines.append("}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--body", required=True, help="32-byte printable flag body")
    ap.add_argument("--seed", default=str(DEFAULT_SEED),
                    help="integer seed (decimal or 0x-prefixed)")
    args = ap.parse_args()

    seed = int(args.seed, 0)
    body = args.body.encode("ascii")
    if len(body) != 32:
        raise SystemExit(f"body must be 32 bytes, got {len(body)}")
    if any(b < 0x21 or b > 0x7E for b in body):
        raise SystemExit("body must contain printable ASCII 0x21..0x7e only")

    rng = SplitMix64(seed)
    sbox = gen_sbox(rng)
    # Standard SM4 FK/CK; only the S-box is custom.
    fk = [0xA3B1BAC6, 0x56AA3350, 0x677D9197, 0xB27022DC]
    ck = [
        0x00070E15, 0x1C232A31, 0x383F464D, 0x545B6269,
        0x70777E85, 0x8C939AA1, 0xA8AFB6BD, 0xC4CBD2D9,
        0xE0E7EEF5, 0xFC030A11, 0x181F262D, 0x343B4249,
        0x50575E65, 0x6C737A81, 0x888F969D, 0xA4ABB2B9,
        0xC0C7CED5, 0xDCE3EAF1, 0xF8FF060D, 0x141B2229,
        0x30373E45, 0x4C535A61, 0x686F767D, 0x848B9299,
        0xA0A7AEB5, 0xBCC3CAD1, 0xD8DFE6ED, 0xF4FB0209,
        0x10171E25, 0x2C333A41, 0x484F565D, 0x646B7279,
    ]
    mk = [rng.word() for _ in range(4)]
    iv = bytes(rng.byte() for _ in range(16))

    # Store the Go master key as two XOR shares so a simple contiguous-key
    # scan does not find it. Derived from mk without consuming RNG state.
    share_seed = hashlib.sha256(
        b"GoGoGo-master-key-share" + b"".join(struct.pack("<I", v) for v in mk)
    ).digest()
    mk_mask = list(struct.unpack("<4I", share_seed[:16]))
    mk_share_a = [mk[i] ^ mk_mask[i] for i in range(4)]

    rk = key_schedule(mk, fk, ck, sbox)
    target = encrypt_mode(body, rk, sbox, iv)
    if decrypt_mode(target, rk, sbox, iv) != body:
        raise SystemExit("self-check failed: mode is not invertible")

    root = Path(__file__).resolve().parent.parent
    src_dir = root / "src"

    go = """// Code generated by scripts/gen_constants.py; DO NOT EDIT.

package main

"""
    go += fmt_go_bytes("sbox", sbox) + "\n\n"
    go += fmt_go_u32("roundFK", fk) + "\n\n"
    go += fmt_go_u32("roundCK", ck) + "\n\n"
    go += fmt_go_u32("masterKeyA", mk_share_a) + "\n\n"
    go += fmt_go_u32("masterKeyB", mk_mask) + "\n\n"
    go += fmt_go_hex_bytes("ivBlock", iv) + "\n\n"
    go += fmt_go_hex_bytes("targetBlock", target) + "\n"
    (src_dir / "constants.go").write_text(go, encoding="utf-8", newline="\n")

    print("constants written")
    print("  src/constants.go")
    print(f"target ciphertext: {target.hex()}")
    print("self-check: decrypt(encrypt(body)) == body")


if __name__ == "__main__":
    main()
