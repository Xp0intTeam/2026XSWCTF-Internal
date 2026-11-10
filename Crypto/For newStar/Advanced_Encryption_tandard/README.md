* **题目名称：** Advanced Encryption tandard

* **题目类型：** Crypto

* **题目难度：** 中等

* **出题人：** LXl491214

* **考点：**

1. AES 的加密流程

2. 高斯消元法解一元方程

* **描述：**

AES 加密的 S 盒太大了，所以我把它去掉了。

（注：本题的 `flag` 有意义）

* **flag：** [CLEET]XSWCTF{S-box secures AES: one lookup, big confusion; high security, pure crypto magic [TEAM_HASH]}

* **Writeup：**

可以发现，去掉 `S` 盒以后的 `AES` 加密过程实际上是密钥（`secret_key`，视为 $128$ 个 $\mathbf{GF}(2)$ 上的元素）和明文（视为另外 $128$ 个 $\mathbf{GF}(2)$ 上的元素）在 $\mathbf{GF}(2)$ 上的线性运算。由于明文 `msg` 的前 $7$ 字节已知（为 `XSWCTF`），最后 $1$ 字节也已知（为 `}`），倒数第 $13$ 至倒数第 $2$ 字节均为十六进制字符（最高的比特为 $0$，次高比特与第四高的比特的异或值为 $1$），而其它字节均为可打印字符（最高的比特为 $0$），于是将密钥视为 $128$ 个 $\mathbf{GF}(2)$ 上的变量，先按照加密流程进行符号计算，再对照明文 `msg` 和密文 `enc` 列出若干一次方程，再解列出的方程组即可得到所有可能的密钥，最后逐个尝试所有密钥，找出意义最明显的 `flag`（可使用 `AI`）即可得到 `flag`。
