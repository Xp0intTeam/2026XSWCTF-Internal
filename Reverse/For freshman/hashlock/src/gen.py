#!/usr/bin/env python3
"""
根据 FLAG 生成 hashlock.c 使用的期望值表(table.h)。

链式规则与 hashlock.c 中 check() 一致:
    state 初始为 IV
    state = SHA256(state || flag[i]) 前 4 字节
    expected[i] = 更新后的 state

用法: python3 gen.py > table.h && make
"""
import hashlib

FLAG = b"flag{br3ak_1t_byt3_by_byt3}"
IV = bytes([0x58, 0x53, 0x57, 0x43])  # "XSWC",与 hashlock.c 中 IV 保持一致


def gen(flag: bytes):
    state = IV
    rows = []
    for c in flag:
        state = hashlib.sha256(state + bytes([c])).digest()[:4]
        rows.append(state)
    return rows


if __name__ == "__main__":
    rows = gen(FLAG)
    print("/* 由 gen.py 生成,勿手改;修改 FLAG 后重新运行: python3 gen.py > table.h */")
    print("#define FLAG_LEN %d" % len(FLAG))
    print("static const unsigned char expected[FLAG_LEN][4] = {")
    for r in rows:
        print("    {%s}," % ", ".join("0x%02x" % b for b in r))
    print("};")
