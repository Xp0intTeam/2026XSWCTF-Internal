* **题目名称：** 解决“DDH”

* **题目类型：** Crypto

* **题目难度：** 普通

* **出题人：** LXl491214

* **考点：**

1. `BSGS` 等求解离散对数的方法

2. 乘法群中元素的阶及其有关性质

* **描述：** (ˉ﹃ˉ) 我，解决 `DDH` 问题，尊嘟假嘟？o.O

* **flag：** [CLEET]XSWCTF{a minor modification can turn an intractable problem into a tractable one [TEAM_HASH]}

* **Writeup：**

可以发现，由于质数 $p$ 从所有 $1024$ 比特的质数中均匀选取，因此对于一个充分大的区间 $[\mathtt{LB},\mathtt{UB}]$，有相当的概率存在 $\varphi(p)=p-1$ 的一个因子 $f$ 满足 $\mathtt{LB}\le f\le\mathtt{UB}$。于是对每组 $(i,a,b,c)$，考虑通过判断 $a\times b\equiv c\pmod{f}$ 是否成立来判断 $a\times b\equiv c\pmod{\varphi(p)}$ 是否成立，进而还原 $i$ 的值。具体地，在选取 $f$ 的同时要求对 $f$ 的每个质因子 $c$ 均有 $g^{\frac{\varphi(p)}{c}}\not\equiv 1\pmod p$（这在所有 $c$ 都足够大时仅有极小概率发生），这样 $\left(g^{\frac{\varphi(p)}{f}}\right)^0\bmod p,\left(g^{\frac{\varphi(p)}{f}}\right)^1\bmod p,\cdots,\left(g^{\frac{\varphi(p)}{f}}\right)^{f-1}\bmod p$ 两两不同，且 $\left(g^{\frac{\varphi(p)}{f}}\right)^f\equiv g^{\varphi(p)}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^0\equiv 1\pmod p$。此时，由于
$$
\begin{cases}
x^{\frac{\varphi(p)}{f}}\equiv\left(g^a\right)^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^a\pmod p\\
y^{\frac{\varphi(p)}{f}}\equiv\left(g^b\right)^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^b\pmod p\\
z^{\frac{\varphi(p)}{f}}\equiv\left(g^c\right)^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^c\pmod p
\end{cases}
$$
因此可以通过 `BSGS` 等算法在 $O(\sqrt{\mathtt{UB}})$ 次运算内求出整数 $a',b',c'\in[0,f)$，使得
$$
\begin{cases}
x^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^{a'}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^a\pmod p\\
y^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^{b'}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^b\pmod p\\
z^{\frac{\varphi(p)}{f}}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^{c'}\equiv\left(g^{\frac{\varphi(p)}{f}}\right)^c\pmod p
\end{cases}
$$
可以发现，求出的 $a',b',c'$ 满足 $\begin{cases}a'\equiv a\pmod f\\ b'\equiv b\pmod f\\ c'\equiv c\pmod f\end{cases}$，于是检验 $a'\times b'\equiv c'\pmod f$ 是否成立等价于检验 $a\times b\equiv c\pmod f$ 是否成立。由于这种方法仅在 $i=\mathtt{'0'}$ 时有 $\frac{\frac{\varphi(p)}{f}-1}{\varphi(p)-1}<\frac{\frac{\varphi(p)}{f}}{\varphi(p)}=\frac{1}{f}\le\frac{1}{\mathtt{LB}}$ 的概率出错，因此当 $\mathtt{LB}$ 充分大（如 $\mathtt{LB}\ge 10^7$）时可近似认为这种方案不会出错（不出错的概率至少为 $\left(1-\frac{1}{10^7}\right)^{1024}\ge 99.98976\%$）。还原所有 $i$ 的值后，根据题目中的方法逆向计算即可得到 `flag`。

为了兼顾解法的运行时间，可取 $\mathtt{LB}=10^7$、$\mathtt{UB}=10^9$。此外，分解 $\varphi(p)$ 的质因数得到 $f$ 时可使用 `yafu` 等工具，也可以利用 $f\le\mathtt{UB}$ 的性质，逐个试除 $[2,\mathtt{PB}]$（$\mathtt{PB}$ 为一常数，可取 $10^7$）中的每个素数并组合满足 $g^{\frac{\varphi(p)}{c}}\not\equiv 1\pmod p$ 的 $c$ 得到 $f$。