#!/usr/bin/env python3
import base64


KEY = base64.b64decode("UHlJbnN0NGxsZXI=")  # -> b"PyInst4ller"
CIPHER = bytes.fromhex(
    "0175ce74d2e9ceb08f163d6cafa3c079"
    "71cdeac94e73886ef3cc0fd33dd24bd0"
    "3edba13e9dfafdcee1ed68"
)


def rc4(key: bytes, data: bytes) -> bytes:
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) & 0xFF
        S[i], S[j] = S[j], S[i]
    i = j = 0
    out = bytearray()
    for b in data:
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        S[i], S[j] = S[j], S[i]
        out.append(b ^ S[(S[i] + S[j]) & 0xFF])
    return bytes(out)


if __name__ == "__main__":
    print(rc4(KEY, CIPHER).decode())
