# Writeup

一道 Rust 写的 VM 逆向题，静态分析，不需要动态调试。

```bash
$ file vmp
vmp: ELF 64-bit LSB pie executable, x86-64, static-pie linked, stripped
```

64 位 ELF，静态链接，符号被 strip 了，Rust 写的（`strings` 能看到一堆 rustc 的路径和版本号）。

strings 查看明文，能看见 `"flag: wrong!"` 和 `"correct!"`，还有个 `"xsw_key_2026"` 藏在加密数据附近——后面会用到。

搜字符串的交叉引用。`"flag: wrong!"` 在 `0x503b3`，`"correct!"` 在 `0x503c0`，在代码段里搜 rip-relative 的 LEA 指令，定位到这两个字符串分别在 `0x86f5` 和 `0x8cff` 被引用。

`0x8cff` 附近的逻辑长这样：

```asm
8cfa:  call   0x9097          ; 核心验证函数
8cff:  lea    rcx, "correct!"
8d06:  lea    rdi, "flag: wrong!"
8d0d:  test   al, al
8d0f:  cmovne rdi, rcx        ; al != 0 就输出 correct!
```

所以 `0x9097` 返回 1 就能过。`0x9097` 里实现了一个基于栈的自定义虚拟机。

紧跟着 `"correct!\n"` 字符串（`0x503c9` 开始）有 205 字节的加密数据，每个字节异或 `0xA3` 就能解密：

```
原始: a2 db a2 d0 a2 d4 a2 fc a2 c8 ...
解密: 01 78 01 73 01 77 01 5f 01 6b ...
```

操作码在 `0x5d670` 有一张函数指针表，对着反汇编看每个 handler 在干嘛：

- **0x01 PUSH_IMM** — 从字节码读一个字节压栈
- **0x02 XOR** — 弹两个，异或后压回去
- **0x03 CMP_EQ** — 弹两个，相等压 1，不等压 0
- **0x04 JZ** — 弹一个，为 0 就跳转（16 位有符号偏移）
- **0x06 READ_INPUT** — 从用户输入读一个字节压栈
- **0x07 SET_FLAG** — 设标志为 1
- **0x08 CLR_FLAG** — 设标志为 0
- **0x09 SWAP** — 交换栈顶两个
- **0x0C BUILD_BUF** — 弹 N 个值建 buffer，做密钥调度
- **0x0D ACCUM** — 密钥流步进，异或输入字节
- 0x00/0x05/0x0A/0x0B — 全是 NOP

把解密后的字节码按操作码格式反汇编：

```
 0: PUSH_IMM 'x'
 2: PUSH_IMM 's'
 4: PUSH_IMM 'w'
 6: PUSH_IMM '_'
 8: PUSH_IMM 'k'
10: PUSH_IMM 'e'
12: PUSH_IMM 'y'
14: PUSH_IMM '_'
16: PUSH_IMM '2'
18: PUSH_IMM '0'
20: PUSH_IMM '2'
22: PUSH_IMM '6'
24: PUSH_IMM 12
26: BUILD_BUF             ← 把上面 12 个字符当成密钥调度

27: READ_INPUT            ← 读 input[0]
28: ACCUM                 ← RC4 步进，异或密钥流
29: PUSH_IMM 0x6e         ← 期望值
31: CMP_EQ
32: JZ fail               ← 不相等就挂

35: READ_INPUT            ← 读 input[1]
36: ACCUM
37: PUSH_IMM 0x53
39: CMP_EQ
40: JZ fail

...（重复 22 次）...

203: SET_FLAG              ← 全部通过
204: CLR_FLAG              ← 失败出口
```

22 轮验证，每轮都是"读一个输入、XOR 密钥流、和期望值比对"。全部通过就赢。

## 算法还原

### BUILD_BUF 干了什么

这 12 个字符是依次压栈的：`x → s → w → _ → k → e → y → _ → 2 → 0 → 2 → 6`

BUILD_BUF 弹出来的时候顺序反了（LIFO），buffer 里是 `"6202_yek_wsx"`。然后它做了一个**整体反转**——`buf[0]↔buf[11]`, `buf[1]↔buf[10]`... 反转完变回 `"xsw_key_2026"`。

接着就是标准 RC4 的 KSA：S-Box 初始化为 0~255，用这个 12 字节密钥 shuffle 一轮。

### ACCUM 干了什么

标准 RC4 的 PRGA：i 递增，j 累加 S[i]，swap，取 `S[S[i]+S[j]]` 作为密钥流字节，跟输入字节异或。

- 密钥: `xsw_key_2026`
- 验证逻辑: `(input[i] ⊕ keystream[i]) == expected[i]`, i = 0..21

## 解密

22 个期望值从字节码里扒出来：

```
6e 53 ef b6 fe d1 f4 ec 3c 61 c1 d4 74 6d 6c 35 8d 04 91 1a 58 41
```

RC4 跑一下：

```python
def rc4(key, n):
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) % 256
        S[i], S[j] = S[j], S[i]
    
    i = j = 0
    ks = []
    for _ in range(n):
        i = (i + 1) % 256
        j = (j + S[i]) % 256
        S[i], S[j] = S[j], S[i]
        ks.append(S[(S[i] + S[j]) % 256])
    return ks

key = b"xsw_key_2026"
expected = [0x6e,0x53,0xef,0xb6,0xfe,0xd1,0xf4,0xec,
            0x3c,0x61,0xc1,0xd4,0x74,0x6d,0x6c,0x35,
            0x8d,0x04,0x91,0x1a,0x58,0x41]

ks = rc4(key, 22)
flag = bytes(e ^ k for e, k in zip(expected, ks))
print(flag)  # b'XSWCTF{rc4_vmp_s0_fun}'
```

## Flag

```
XSWCTF{rc4_vmp_s0_fun}
```