# ezxor

# 题目信息

## 基本信息
- **题目名称**: ezxor
- **题目分类**: RE
- **难度等级**: Normal
- **分值**: 400分

## 题目描述

来点冷门语言

AI 分级：A2 full access

## 知识点

- GHC / Haskell 逆向
- GHC 静态闭包与 Integer 字面量布局
- SplitMix64 / RNG + seed 还原
- strip 后的静态数据定位

## 预期解

### 一、初步侦察

附件只有一个 `attachment.xz`，先解压到工作目录（原件未改动）：

```text
$ file attachment.xz
attachment.xz: XZ compressed data, checksum CRC64
$ xz -dc attachment.xz > attachment_unpacked.bin
$ file attachment_unpacked.bin
attachment_unpacked.bin: ELF 64-bit LSB executable, x86-64, version 1 (SYSV),
    dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2,
    BuildID[sha1]=a1a2a1a822cd2b7d810f1ad4896294e4fba48afd, for GNU/Linux 3.2.0, stripped
```

`readelf -SW` 显示 `.text` 约 0xDFDC1 字节、`.rodata` 约 0x19B90 字节、`.data` 约 0x18B98 字节，入口点 0x409C50，是 non-PIE 的 `EXEC`。动态依赖为：

```text
libm.so.6  libgmp.so.10  libc.so.6  libffi.so.8  libnuma.so.1
```

二进制中出现了明显的 GHC RTS 字符串（`rts_evalStableIOMain`、`BLOCKING_QUEUE_CLEAN object (%p) entered!`、`ghc-internal:GHC.Internal...`）以及 `bytestring-0.12.2.0-inplace:Data.ByteString.Internal.Type.BS`，可以断定这是一个 GHC（Haskell）编译出的程序，并且被 strip 过，所以没有符号表。

直接运行：

```text
$ printf 'flag{test}\n' | ./attachment_unpacked.bin
Enter flag: Wrong
$ echo $?
1
```

程序会读取一行输入，打印 `Enter flag: `，然后输出 `Wrong` 或 `Correct`。

`strings` 中与逻辑直接相关的字符串有：

```text
Generated
e052b0aca2df0fa8
challenge.hs
!!
Wrong
Correct
Enter flag:
```

### 二、分析过程

#### 1. 从用户 rodata 中提取常量

本程序中用户模块的 `.rodata` 被放在最前面（vaddr 0x4E5000）。逐字节 dump 得到：

```text
0x4e5000  "Generated"
0x4e500a  "main"
0x4e500f  "e052b0aca2df0fa8"      <- 16 个十六进制字符的字符串字面量
0x4e5020  b9 e5 e4 1c 6d 47 58 bf  <- 小端 0xbf58476d1ce4e5b9（Integer 字面量）
0x4e5029  eb 11 31 13 bb 49 d0 94  <- 小端 0x94d049bb133111eb（Integer 字面量）
0x4e5032  15 7c 4a 7f b9 79 37 9e  <- 小端 0x9e3779b97f4a7c15（Integer 字面量）
0x4e503b  "challenge.hs"
0x4e5048  "!!"
0x4e504b  "Wrong"
0x4e5051  "Correct"
0x4e5059  "Enter flag: "
```

这三个 64 位立即数非常关键，它们正是 splitmix64 所用的三个常量：

```text
MUL1  = 0xbf58476d1ce4e5b9
MUL2  = 0x94d049bb133111eb
GAMMA = 0x9e3779b97f4a7c15   （黄金比例增量）
```

代码里也确认了这是 Haskell 的 `Integer` 字面量构造：先分配 `ARR_WORDS`（`stg_ARR_WORDS_info`）并 `memcpy` 8 字节，再包成 `IP_con_info`（大整数 IP 构造子），相关代码在 0x40AB48 / 0x40ADF8 / 0x41872F 等位置。

`!!` 字符串和 `challenge.hs` 是 GHC 为 `!!` 生成调用栈（SrcLoc）时留下的，说明源码里用过列表下标。

#### 2. 找到 32 字节的目标表

在 `.data`（vaddr 0x50D6D0 起）发现一张以 0x30 为步长的 boxed-Int CAF 表，每项布局为 `[I# info][payload][CAF 代码指针]`，payload 依次是：

```text
0x49 0xee 0xf7 0x1b 0x23 0x1d 0xfc 0xfc
0x26 0xce 0xb3 0x3a 0xd7 0x9d 0x0c 0x57
0x7f 0x7c 0xed 0x7f 0xd7 0x27 0x00 0xa3
0x78 0x60 0xd2 0x38 0xbc 0x5e 0x88 0x84
```

共 32 字节，看起来就是密文/目标值。对应的 CAF 入口代码位于 0x409D48、0x409DB8、…、0x40AAD8（等间隔 0x70），可以用于动态断点观察。

#### 3. 行为实验：输入长度必须先等于 32

用 `qemu-x86_64 -d exec` 记录执行过的基本块（guest PC），并在 gdb 中对比不同输入：

* 长度 0/1/10/100/1000 的输入：在 0x419708 处拿到一个"长度不符"的布尔值，直接走 `Wrong` 分支；
* 长度恰好 32 的输入：上述 32 个 boxed-Int 目标常量全部会被求值，然后进入真正的检查逻辑。

因此第一步条件是 `length input == 32`。

#### 4. 动态恢复 splitmix64 keystream

在最终比较的继续点 `0x4197C0` 断下（此时 `%rbx` 是本次校验返回的 `Bool`），扫描 Haskell 堆中的 `ARR_WORDS`/BigNat（info = `stg_ARR_WORDS_info` = 0x4C5F70，长度 8）可以得到大量 64 位的中间值。例如（输入为 32 个 `A`）：

```text
0xfe6e0f94c51f032f
0x81744230ece39a82
0xfb354b0bb9307896
0xf2cc48e8b250ee7c
0xbfd88c5ba8243b58
...
0xbab14eebb952d912
...
```

把这些值与 splitmix64 运算比对，发现完全吻合。令：

```text
seed = int("e052b0aca2df0fa8", 16) = 0xe052b0aca2df0fa8
mix(z) = (z xor (z >> 30)) * MUL1
         then (z xor (z >> 27)) * MUL2
         then z xor (z >> 31)          （全部 mod 2^64）
```

则第 k 个 keystream 输出为

```text
state_k = seed + k * GAMMA
next_k  = mix(state_k)
```

实测：

```text
next_1 = mix(seed + 1*GAMMA) = 0xfe6e0f94c51f032f
next_2 = mix(seed + 2*GAMMA) = 0x81744230ece39a82
next_3 = mix(seed + 3*GAMMA) = 0xfb354b0bb9307896
next_4 = mix(seed + 4*GAMMA) = 0xf2cc48e8b250ee7c
next_5 = mix(seed + 5*GAMMA) = 0xbfd88c5ba8243b58
```

与堆中扫描到的 BigNat 值一一对应（小于 2^63 的输出会被 GHC 用 `IS` 小整数表示，因此不出现在 BigNat 扫描结果里，但按公式补全后序列完全连续）。

#### 5. 还原逐字节异或关系

目标表 32 字节按"每个输入字符对应一个 splitmix 输出"排列。逐字节测试 `目标字节 XOR keystream 低字节`，当使用 `next_{i+1}` 的低字节时，结果直接以 `flag{` 开头：

```text
input[i] = target[i] XOR (next_{i+1} & 0xff)
```

计算得到：

```text
flag{XPh4jKSDVifMx00PRNdG3VwUIK}
```

长度正好 32，与长度检查一致。

### 四、提取/求解脚本

```python
#!/usr/bin/env python3
import subprocess

BIN = "attachment_unpacked.bin"


def main():
    with open(BIN, "rb") as f:
        d = f.read()

    # ---- 用户 .rodata（vaddr 0x4e5000 -> 文件偏移 0xe5000）----
    seed_str = d[0xe500f:0xe501f].decode("ascii")      # "e052b0aca2df0fa8"
    seed = int(seed_str, 16)

    # Integer 字面量以小端 8 字节存储
    mul1 = int.from_bytes(d[0xe5020:0xe5028], "little")  # 0xbf58476d1ce4e5b9
    mul2 = int.from_bytes(d[0xe5029:0xe5031], "little")  # 0x94d049bb133111eb
    gamma = int.from_bytes(d[0xe5032:0xe503a], "little")  # 0x9e3779b97f4a7c15

    # ---- 32 字节目标表：.data vaddr 0x50d6d0 -> 文件偏移 0x10c6d0 ----
    # 每项 0x30 字节，[I# info][payload(byte)][CAF code ptr]...
    target = [d[0x10c6d0 + 0x30 * i + 8] for i in range(32)]

    MASK = (1 << 64) - 1

    def mix(z):
        z = (z ^ (z >> 30)) * mul1 & MASK
        z = (z ^ (z >> 27)) * mul2 & MASK
        return z ^ (z >> 31)

    state = seed
    flag = bytearray()
    for i in range(32):
        state = (state + gamma) & MASK   # splitmix64: 先 += GAMMA
        ks = mix(state)                  # 再混合
        flag.append(target[i] ^ (ks & 0xFF))

    flag = bytes(flag)
    print("seed   =", seed_str, hex(seed))
    print("target =", " ".join(f"{b:02x}" for b in target))
    print("flag   =", flag.decode())

    # ---- 用原程序验证 ----
    p = subprocess.run(["./" + BIN], input=flag + b"\n",
                       capture_output=True, timeout=10)
    print((p.stdout + p.stderr).decode().strip(), "| exit", p.returncode)


if __name__ == "__main__":
    main()
```

运行结果：

```text
seed   = e052b0aca2df0fa8 0xe052b0aca2df0fa8
target = 49 ee f7 1b 23 1d fc fc ... 5e 88 84
flag   = flag{XPh4jKSDVifMx00PRNdG3VwUIK}
Enter flag: Correct | exit 0
```

### 五、验证结果

用原程序直接验证恢复出的 flag：

```text
$ printf 'flag{XPh4jKSDVifMx00PRNdG3VwUIK}\n' | ./attachment_unpacked.bin
Enter flag: Correct
$ echo $?
0
```

程序输出 `Correct`，退出码 0，验证通过。

### 六、最终 flag

```text
flag{XPh4jKSDVifMx00PRNdG3VwUIK}
```

## 加固说明

除 strip 外，二进制还做了三项针对动态分析的加固：

1. **堆基址 ASLR**：`reserve.c` 里的 ELF constructor 在 GHC RTS 启动前用 `MAP_FIXED_NOREPLACE` 占住默认堆基址 `0x4200000000`，RTS 的大块 mmap 只能落到内核 ASLR 选择的随机地址（实测每次运行不同）。Debian 的 GHC 静态库不是 PIC，无法直接开 PIE，这是等效的堆随机化方案。
2. **块级双射校验**：每 8 字节打包后经 `mix64` 双射再比较；既消除了“keystream 与目标字节成对出现在堆上”的差分入口，又保证校验接受的输入唯一（不是 hash 那种多 preimage 的弱校验）。
3. **分配扰动**：`main` 用 `getCPUTime` 生成一个长度随机的 padding 列表并在校验期间保持存活，使堆上结构的位置逐次运行发生偏移。

动态分析仍然可以做（调试器能观察任何本地计算），但不再是“固定堆基址 + 单循环断点”这种低成本路径。

# Flag

`flag{XPh4jKSDVifMx00PRNdG3VwUIK}`
