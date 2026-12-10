#!/usr/bin/env python3
"""Generate Generated.hs (seed + ciphertext) for ezxor.

Usage: gen_keydata.py <flag> [seed_hex]

If seed_hex is omitted, a random 64-bit seed is generated.

The keystream is derived from the seed with SplitMix64, directly for the whole
message (no cycle):
    ks[i] = low8(mix64(seed + (i + 1) * GAMMA))      i = 0..len(flag)-1
The ciphertext is then flag XOR ks. The keystream never appears in the
generated Haskell source.

The generated module also contains checkBlocks: a fully unrolled, bijective
block check. Each 8-byte block of (input XOR keystream) and the corresponding
ciphertext block are packed into Word64 and passed through the SplitMix64
mix64 bijection; the mixed values are compared/accumulated. Since packing and
mix64 are injective, the check accepts exactly one input (the flag).
"""
import secrets
import sys

GAMMA = 0x9E3779B97F4A7C15
M1 = 0xBF58476D1CE4E5B9
M2 = 0x94D049BB133111EB
MASK = (1 << 64) - 1


def mix64(z):
    z = ((z ^ (z >> 30)) * M1) & MASK
    z = ((z ^ (z >> 27)) * M2) & MASK
    return (z ^ (z >> 31)) & MASK


def keystream_from_seed(seed, length):
    out = bytearray()
    state = seed
    for _ in range(length):
        state = (state + GAMMA) & MASK
        out.append(mix64(state) & 0xFF)
    return bytes(out)


def hs_list(bs):
    return "[" + ", ".join(f"0x{b:02x}" for b in bs) + "]"


def main():
    if len(sys.argv) < 2:
        sys.exit(f"usage: {sys.argv[0]} <flag> [seed_hex]")

    flag = sys.argv[1].encode()

    if len(sys.argv) > 2:
        seed_hex = sys.argv[2].lower().removeprefix("0x")
        if len(seed_hex) != 16 or any(c not in "0123456789abcdef" for c in seed_hex):
            sys.exit("seed must be exactly 16 hex characters (64 bits)")
    else:
        seed_hex = secrets.token_hex(8)

    keystream = keystream_from_seed(int(seed_hex, 16), len(flag))
    ciphertext = bytes(b ^ k for b, k in zip(flag, keystream))

    n = len(ciphertext)

    print("module Generated (seedHex, ciphertext, mix64, checkBlocks) where")
    print()
    print("import Data.Bits (xor, shiftR, shiftL, (.|.))")
    print("import Data.Word (Word8, Word64)")
    print()
    print("seedHex :: String")
    print(f'seedHex = "{seed_hex}"')
    print()
    print("ciphertext :: [Word8]")
    print(f"ciphertext = {hs_list(ciphertext)}")
    print()
    print("mix64 :: Word64 -> Word64")
    print("mix64 z0 =")
    print("    let z1 = (z0 `xor` (z0 `shiftR` 30)) * 0xbf58476d1ce4e5b9")
    print("        z2 = (z1 `xor` (z1 `shiftR` 27)) * 0x94d049bb133111eb")
    print("    in z2 `xor` (z2 `shiftR` 31)")
    print()
    print("-- bijective block check: pack8 (input xor keystream) and the")
    print("-- ciphertext block, then mix both; equality is preserved exactly.")
    print("checkBlocks :: [Word8] -> [Word8] -> [Word8] -> Word64")

    kpat = "(" + ":".join(f"k{i}" for i in range(n)) + ":_)"
    xpat = "(" + ":".join(f"x{i}" for i in range(n)) + ":_)"
    cpat = "(" + ":".join(f"c{i}" for i in range(n)) + ":_)"
    print(f"checkBlocks {kpat}")
    print(f"            {xpat}")
    print(f"            {cpat} =")

    def pack_expr(terms):
        expr = terms[0]
        for j, term in enumerate(terms[1:], start=1):
            expr += f" .|. ({term} `shiftL` {8 * j})"
        return expr

    q, r = divmod(n, 8)
    bindings = []
    diffs = []
    for b in range(q):
        idx = range(8 * b, 8 * b + 8)
        enc = pack_expr([f"fromIntegral (x{i} `xor` k{i})" for i in idx])
        tgt = pack_expr([f"fromIntegral c{i}" for i in idx])
        bindings += [
            (f"e{b}", enc),
            (f"t{b}", tgt),
            (f"d{b}", f"mix64 e{b} `xor` mix64 t{b}"),
        ]
        diffs.append(f"d{b}")
    if r:
        idx = range(8 * q, n)
        enc = pack_expr([f"fromIntegral (x{i} `xor` k{i})" for i in idx])
        tgt = pack_expr([f"fromIntegral c{i}" for i in idx])
        bindings += [
            ("eR", enc),
            ("tR", tgt),
            ("dR", "mix64 eR `xor` mix64 tR"),
        ]
        diffs.append("dR")

    for j, (name, expr) in enumerate(bindings):
        if j == 0:
            print(f"    let {name} = {expr}")
        else:
            print(f"        {name} = {expr}")
    print("    in " + " .|. ".join(diffs))
    print("checkBlocks _ _ _ = 1")


if __name__ == "__main__":
    main()
