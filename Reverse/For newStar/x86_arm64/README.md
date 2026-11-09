# x86_arm64

# 题目信息

## 基本信息
- **题目名称**: x86_arm64
- **题目分类**: RE

## 题目描述

x86 抄 arm64 的作业，终于也有了 32 个通用寄存器

## 知识点

魔改 XXTEA

## 预期解

`file` 一下是个普通 x86-64 ELF（符号已经 strip 掉了），直接跑就翻车：

```
$ ./challenge
Illegal instruction
```

因为这题里面是 APX 指令（`pushp` / `popp` / `setzune`，以及占了大头的 `{nf}` 三操作数形式），当前已发布的 CPU 根本执行不了，这里使用 Intel SDE：

```
$ sde -dmr -- ./challenge
flag:
```

Ghidra 目前解析不了 APX，反编译只有空壳，只能手动反汇编：

```c
/* WARNING: Control flow encountered bad instruction data */
void main(void) {
  /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}
```

`strings` 里除了提示语什么都没有：

```
$ strings challenge
...
flag:
try again
correct
```

所以开始手撕。符号被 strip 了，但是可以容易地找出 main prologue：

```
    1170:       pushp  rbx
```

顺着往下读就能还原算法：

- `add ebx,0x9e3779c9` + `e = (sum >> 2) & 3` + `v[p] += MX(...)` 这套调度  是 **XXTEA**，但常量被改过：`DELTA = 0x9E3779C9`；
- 混合函数 `MX(z, y, s, k) = ((z >> 3 ^ y << 4) + (y >> 5 ^ z << 2)) ^ ((s ^ y) + (k ^ z))`： 移位从标准的 `5,2,3,4` 改成了 `3,4,5,2`
- 密钥（4x `uint32_t`） `.rodata` 0x20a0
- 密文（64 bytes） `.rodata` 0x2060

```
$ objdump -s -j .rodata challenge
 2060 7025c22a 9cf05080 d0d390cd 3451c1aa
 2070 bb6dfc6d e81fcb3c f0a7114a 885f09fd
 2080 fd3f5599 072007e7 69709a6c 8b6b7ccc
 2090 60824808 948590c7 01325312 30f652d6
 20a0 dbe8a700 7a9cde22 1fac7f94 fafbc644
```

exp:

```python
import struct

MASK = 0xffffffff
DELTA = 0x9E3779C9
ROUNDS = 6 + 52 // 16

def mx(z, y, s, k):
    a = ((z >> 3) ^ (y << 4)) & MASK
    b = ((y >> 5) ^ (z << 2)) & MASK
    c = ((s ^ y) + (k ^ z)) & MASK
    return (((a + b) & MASK) ^ c)

v = [
    0x2ac22570, 0x8050f09c, 0xcd90d3d0, 0xaac15134,
    0x6dfc6dbb, 0x3ccb1fe8, 0x4a11a7f0, 0xfd095f88,
    0x99553ffd, 0xe7072007, 0x6c9a7069, 0xcc7c6b8b,
    0x08488260, 0xc7908594, 0x12533201, 0xd652f630,
]
key = [0x00a7e8db, 0x22de9c7a, 0x947fac1f, 0x44c6fbfa]

s = (DELTA * ROUNDS) & MASK
y = v[0]
for _ in range(ROUNDS):
    e = (s >> 2) & 3
    for p in range(15, 0, -1):
        z = v[p - 1]
        v[p] = (v[p] - mx(z, y, s, key[(p & 3) ^ e])) & MASK
        y = v[p]
    z = v[15]
    v[0] = (v[0] - mx(z, y, s, key[e])) & MASK
    y = v[0]
    s = (s - DELTA) & MASK

print(b"".join(struct.pack("<I", x) for x in v).decode())
```

```
$ python3 solve.py
flag{HUzDWYMBvWy9HFKPvC1qUiaxxyFhZq1zdIS51dxU13DSKbBE66pHTwa20I}
```

拿到的 flag 丢回 SDE 里验证：

```
$ echo 'flag{...}' | sde -dmr -- ./challenge
flag: correct
```

## Flag

`flag{HUzDWYMBvWy9HFKPvC1qUiaxxyFhZq1zdIS51dxU13DSKbBE66pHTwa20I}`
