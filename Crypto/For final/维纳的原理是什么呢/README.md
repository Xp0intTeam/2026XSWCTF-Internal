 **题目名称：**

* **题目类型：** Crypto

* **题目难度：** 普通 

* **出题人：** Baymax

* **考点：** 

1. 维纳攻击

2. 连分数原理

* **描述：**
你有认真看看维纳吗（

* **flag：** XSWCTF{w13n3r_4774ck_15_c0n71nu3d_fr4c710n}

* **Writeup：** 

连分数，核心原理不变：由 $d_h \cdot \text{hint} - 1 = t \cdot \varphi^6$ 得

$$\left|\frac{\text{hint}}{N^6} - \frac{t}{d_h}\right| \approx \frac{6(p+q)}{N} \ll \frac{1}{2d_h^2}$$

```
from Crypto.Util.number import *

N = 
e = 
c = 
hint = 

def iroot(n, k):
    x = 1 << (n.bit_length() // k + 1)
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            return x
        x = y

a, b = hint, N**6
t0, t1, d0, d1 = 0, 1, 1, 0
while b:
    q, r = divmod(a, b)
    t0, t1 = t1, q * t1 + t0
    d0, d1 = d1, q * d1 + d0
    a, b = b, r
    if t1 and (d1 * hint - 1) % t1 == 0:
        phi6 = (d1 * hint - 1) // t1
        phi = iroot(phi6, 6)
        if phi**6 == phi6 and pow(2, phi, N) == 1:
            m = pow(c, pow(e, -1, phi), N)
            print(long_to_bytes(m))
```