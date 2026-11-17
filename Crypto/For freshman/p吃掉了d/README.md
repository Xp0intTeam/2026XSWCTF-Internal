* **题目名称：** p吃掉了d

* **题目类型：** Crypto

* **题目难度：** 容易

* **出题人：** Baymax

* **考点：**

1. 基础数论知识:费马小定理

2. 用coppersmith解（扩展）

* **描述：** 秘密的关键被吃掉了一半，幸好 p 留下了一点“剩菜”。

* **flag：** XSWCTF{p_4t3_d_bu7_l3ft_dp_b3h1nd}

* **Writeup：**

解法一：利用费马小定理，随机选取a，计算gcd(pow(a, e·dp−1, n) − 1, n)就能算出p了，原理如下：

$a^{ed_p-1} = a^{k(p-1)} = (a^{p-1})^k = 1 \mod p$

$a^{ed_p-1} - 1 = k'p$

$p = gcd(a^{ed_p-1}-1,n)$

解法二：用coppersmith来求，主要是提供一种思路:

$ed_p = 1 \mod (p-1)$，可以化为：

$ed_p-1+k = 0 \mod p$

即可以看成 $C+x = 0 \mod p$，也就是
$C+x = 0 \mod n$，符合coppersmith。

俩种解法的exp如下：
```
n = 
e = 
dp = 
c =

## 解法一：费马小定理
from math import gcd
a = 2
A = pow(a, e*dp - 1, n)
p = gcd(A - 1, n)
print(p)

q = n // p
phi = (p-1)*(q-1)
d = inverse_mod(e,phi)
m = power_mod(c,d,n)
from Crypto.Util.number import long_to_bytes
print(long_to_bytes(m))

## 解法二：coppersmith
PR.<x> = PolynomialRing(Zmod(n))
f = e*dp + x - 1
f = f.monic()
roots = f.small_roots(X = 2**333,beta = 0.4)

k = Integer(roots[0])
p = (e*dp+k-1) // k
print(p)

q = n // p
phi = (p-1)*(q-1)
d = inverse_mod(e,phi)
m = power_mod(c,d,n)
from Crypto.Util.number import long_to_bytes
print(long_to_bytes(m))
```
