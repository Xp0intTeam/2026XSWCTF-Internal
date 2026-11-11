* **题目名称：**

* **题目类型：** Crypto

* **题目难度：** 简单

* **出题人：** Baymax

* **考点：**

1. RSA 基本流程：$c = m^e \bmod n$，解密 $d = e^{-1} \bmod \varphi(n)$，$m = c^d \bmod n$

2. 给了 p 就等于给了一切：$q = n / p$，$\varphi(n) = (p-1)(q-1)$

* **描述：**
RSA，梦开始的第一步！

* **flag：** XSWCTF{The_First_Flag_Yor_You}

* **Writeup：**


```python
from Crypto.Util.number import long_to_bytes

n = ...   
e = 65537
c = ...
p = ...

q = n // p
d = pow(e, -1, (p - 1) * (q - 1))
print(long_to_bytes(pow(c, d, n)))
```
