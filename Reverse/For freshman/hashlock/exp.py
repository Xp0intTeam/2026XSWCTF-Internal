"""
hashlock 题解:逐字节爆破。

原理(逆向 hashlock 的 check() 得到):
    state 初始为 IV("XSWC"),每一步
        state = SHA256(state || input[i])[:4]
    且必须等于 expected[i],不匹配立即退出。

SHA256 单向,expected 表里没有明文,逆不出来;
但链上每个位置只有 256 种候选字节,且链式依赖要求按顺序推进——
从第 0 字节起,逐字节枚举 256 种取值,哈希匹配 expected[i] 者即正确字节。
"""
import hashlib
import os
import subprocess

IV = bytes([0x58, 0x53, 0x57, 0x43])  # "XSWC"

# 期望链表,从二进制 .rodata 提取(IDA 中跟 check() 里 memcmp 的第二个参数即可定位)
TABLE = [
    (0x48, 0x42, 0x1a, 0xc4), (0x81, 0x55, 0xf1, 0xc7), (0x6f, 0xfc, 0x09, 0x5b),
    (0x88, 0x0c, 0xef, 0x34), (0xa2, 0x08, 0x36, 0xe6), (0x04, 0x79, 0x29, 0xb8),
    (0x57, 0x3a, 0x3c, 0x3b), (0xeb, 0xf1, 0x0b, 0x01), (0x11, 0x1a, 0x69, 0xcb),
    (0x2f, 0x1a, 0xa0, 0xf4), (0xde, 0x4c, 0xf6, 0xad), (0x63, 0x4f, 0xee, 0xa1),
    (0xb1, 0x91, 0x35, 0x9e), (0x6d, 0x2c, 0xf0, 0x29), (0xcd, 0x7b, 0x3a, 0x1d),
    (0x9e, 0xf4, 0x1f, 0x17), (0x02, 0xa8, 0x2c, 0x84), (0x80, 0x72, 0x98, 0x30),
    (0x8c, 0xac, 0x76, 0x36), (0xa2, 0xbf, 0x0d, 0x71), (0x58, 0x40, 0x36, 0xa6),
    (0xae, 0xa4, 0x93, 0x18), (0x57, 0x9e, 0xc6, 0xcd), (0x06, 0x4c, 0xa3, 0x9d),
    (0x89, 0x75, 0x3c, 0x90), (0x1a, 0xe4, 0xa0, 0xd0), (0x0d, 0x5a, 0xcf, 0x8c),
]


def solve() -> bytes:
    flag = bytearray()
    state = IV
    for i, row in enumerate(TABLE):
        for c in range(256):
            d = hashlib.sha256(state + bytes([c])).digest()[:4]
            if d == bytes(row):
                flag.append(c)
                state = d
                print("[%d/%d] %s" % (i + 1, len(TABLE), bytes(flag).decode(errors="replace")))
                break
        else:
            raise SystemExit("position %d: 256 个候选均不匹配,检查 TABLE/IV 是否抄错" % i)
    return bytes(flag)


def verify(flag: bytes) -> str:
    """把爆破结果喂回二进制确认 Correct"""
    exe = os.path.join(os.path.dirname(os.path.abspath(__file__)), "player", "hashlock")
    try:
        if os.name == "nt":  # Windows 上通过 WSL 运行 ELF
            drive, rest = os.path.splitdrive(exe)
            exe = "/mnt/%s%s" % (drive.lower().rstrip(":"), rest.replace("\\", "/"))
            cmd = ["wsl.exe", exe]
        else:
            cmd = [exe]
        out = subprocess.run(cmd, input=flag + b"\n", capture_output=True, timeout=10).stdout
        return "OK" if b"Correct" in out else "FAIL"
    except Exception:
        return "SKIP(无法本地运行二进制)"


flag = solve()
print("flag = %s" % flag.decode())
print("verify:", verify(flag))
