# -*- coding: utf-8 -*-
"""python4 - PyVault"""
import base64


def ksa(key: bytes) -> list:
    """RC4 Key-Scheduling Algorithm"""
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) & 0xFF
        S[i], S[j] = S[j], S[i]
    return S


def rc4(key: bytes, data: bytes) -> bytes:
    """RC4 Pseudo-Random Generation Algorithm"""
    S = ksa(key)
    i = j = 0
    out = bytearray()
    for b in data:
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        S[i], S[j] = S[j], S[i]
        out.append(b ^ S[(S[i] + S[j]) & 0xFF])
    return bytes(out)


# base64 存放,避免 strings 直接看到 key
KEY = base64.b64decode("UHlJbnN0NGxsZXI=")

# 正确密码(flag)的 RC4 密文
CIPHER = bytes.fromhex(
    "0175ce74d2e9ceb08f163d6cafa3c079"
    "71cdeac94e73886ef3cc0fd33dd24bd0"
    "3edba13e9dfafdcee1ed68"
)


def main() -> None:
    print("=" * 46)
    print("  PyVault v4.0 - your secrets are safe with us")
    print("=" * 46)
    print("The vault key is lost, but the lock still works.")
    try:
        user = input("password> ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nbye.")
        return
    if rc4(KEY, user.encode()) == CIPHER:
        print("[+] Access granted. The password IS the flag.")
    else:
        print("[-] Access denied.")


if __name__ == "__main__":
    main()
