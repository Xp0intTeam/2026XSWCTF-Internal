"""Reference ChaCha20 with a configurable 16-byte constant.

The challenge replaces the usual "expand 32-byte k" constant with a random
16-byte value, so an off-the-shelf ChaCha20 implementation cannot decrypt the
ciphertext until the player recovers that constant from the artifact.
"""

from __future__ import annotations

import struct

MASK32 = 0xFFFFFFFF
BLOCK_LEN = 64


def _rotl32(value: int, count: int) -> int:
    return ((value << count) & MASK32) | (value >> (32 - count))


def _quarter_round(state: list[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & MASK32
    state[d] = _rotl32(state[d] ^ state[a], 16)
    state[c] = (state[c] + state[d]) & MASK32
    state[b] = _rotl32(state[b] ^ state[c], 12)
    state[a] = (state[a] + state[b]) & MASK32
    state[d] = _rotl32(state[d] ^ state[a], 8)
    state[c] = (state[c] + state[d]) & MASK32
    state[b] = _rotl32(state[b] ^ state[c], 7)


def chacha20_block(
    key: bytes,
    nonce: bytes,
    constant: bytes,
    counter: int = 0,
    *,
    legacy: bool = False,
) -> bytes:
    """Return one 64-byte ChaCha20 keystream block.

    ``legacy=False`` uses the IETF layout (32-bit counter, 12-byte nonce).
    ``legacy=True`` uses the original ChaCha20 layout (64-bit counter,
    8-byte nonce).
    """
    if len(key) != 32:
        raise ValueError("key must be 32 bytes")
    if len(constant) != 16:
        raise ValueError("constant must be 16 bytes")

    if legacy:
        if len(nonce) != 8:
            raise ValueError("legacy nonce must be 8 bytes")
        if not 0 <= counter <= 0xFFFFFFFFFFFFFFFF:
            raise ValueError("counter must fit in 64 bits")
        state = (
            list(struct.unpack("<4I", constant))
            + list(struct.unpack("<8I", key))
            + [counter & MASK32, (counter >> 32) & MASK32]
            + list(struct.unpack("<2I", nonce))
        )
    else:
        if len(nonce) != 12:
            raise ValueError("IETF nonce must be 12 bytes")
        if not 0 <= counter <= MASK32:
            raise ValueError("counter must fit in 32 bits")
        state = (
            list(struct.unpack("<4I", constant))
            + list(struct.unpack("<8I", key))
            + [counter]
            + list(struct.unpack("<3I", nonce))
        )
    working = state[:]
    for _ in range(10):
        _quarter_round(working, 0, 4, 8, 12)
        _quarter_round(working, 1, 5, 9, 13)
        _quarter_round(working, 2, 6, 10, 14)
        _quarter_round(working, 3, 7, 11, 15)
        _quarter_round(working, 0, 5, 10, 15)
        _quarter_round(working, 1, 6, 11, 12)
        _quarter_round(working, 2, 7, 8, 13)
        _quarter_round(working, 3, 4, 9, 14)

    words = [(working[i] + state[i]) & MASK32 for i in range(16)]
    return struct.pack("<16I", *words)


def chacha20_xor(
    data: bytes,
    key: bytes,
    nonce: bytes,
    constant: bytes,
    counter: int = 0,
    *,
    legacy: bool = False,
) -> bytes:
    """XOR data with the ChaCha20 keystream (encryption and decryption)."""
    out = bytearray()
    for offset in range(0, len(data), BLOCK_LEN):
        keystream = chacha20_block(
            key,
            nonce,
            constant,
            counter + offset // BLOCK_LEN,
            legacy=legacy,
        )
        chunk = data[offset : offset + BLOCK_LEN]
        out.extend(a ^ b for a, b in zip(chunk, keystream))
    return bytes(out)
