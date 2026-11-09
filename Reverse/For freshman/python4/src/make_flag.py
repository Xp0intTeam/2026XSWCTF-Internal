#!/usr/bin/env python3
"""
换 flag 辅助脚本(organizer only)

用法:
    python make_flag.py 'flag{your_new_flag}' [key]

输出可直接粘贴进 python4.py 的 KEY(base64) 与 CIPHER(hex),
改完后运行 build.bat 重新打包即可。
"""
import base64
import sys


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
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    flag = sys.argv[1].encode()
    key = sys.argv[2].encode() if len(sys.argv) > 2 else b"PyInst4ller"
    print(f'KEY   = base64.b64decode("{base64.b64encode(key).decode()}")')
    print(f'CIPHER hex = {rc4(key, flag).hex()}')
    print(f"# self-check: rc4(KEY, CIPHER) -> {rc4(key, rc4(key, flag)).decode()}")
