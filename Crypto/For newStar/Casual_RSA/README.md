* **题目名称：** Casual RSA

* **题目类型：** Crypto

* **题目难度：** 普通

* **出题人：** LXl491214

* **考点：**

1. 质因数分解的困难性

2. 欧拉定理

3. （扩展）中国剩余定理

* **描述：** 就这样吧，反正都差不多。

* **flag：** [CLEET]XSWCTF{factorizing a random integer is not that hard [TEAM_HASH]}

* **Writeup：**

可以发现，分解一个均匀随机选取的 $800$ 比特整数时，有相当的概率并不需要特别长的时间。因此考虑对给出的每对 $(n,c)$，尝试通过对 $n$ 分解质因数（可使用 [`yafu`](https://github.com/bbuhrow/yafu) 或 [`factordb`](https://factordb.com/) 等工具，不一定需要完全分解）并选择若干质因数的方式寻找 $n$ 尽可能大的因数 $n'$，使得 $\gcd(n',c)=1$ 且 $\gcd(\varphi(n'),e)=1$（由于 $n'$ 是通过组合 $n$ 的质因数得来的，因此 $\varphi(n')$ 是容易计算的），并通过计算 $c^{e^{-1}\bmod\varphi(n')}\bmod n'$ 得到 $m\bmod n'$ 的值。然后，利用 $m<2^{8\times 256}=2^{2048}$ 的性质，使用扩展中国剩余定理（也可进一步限制选取的质数，并使用中国剩余定理）还原出 $m$，即可按题中计算 $m$ 的方法逆向操作得到 `flag`。