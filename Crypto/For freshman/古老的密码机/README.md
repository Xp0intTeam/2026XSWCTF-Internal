* **题目名称：**

* **题目类型：** Crypto

* **题目难度：** 简单

* **出题人：** Baymax

* **考点：**

1. 仿射密码 $E(x) = (a \cdot x + b) \bmod 26$

2. 小密钥空间爆破

3. $D(y) = a^{-1}(y - b) \bmod 26$，直接 `pow(a, -1, 26)`

* **描述：**

整理旧机房时，你在前辈的工位抽屉里翻出一沓密文纸带和一台"复古加密机"。
机器侧盖没装，源码就贴在机身内侧——算法看得一清二楚，可惜标签写着：
**"密钥已更换，标签上的是演示值"**。

* **flag：** XSWCTF{crypt0_is_34sy_as_y0u_kn0w_ju5t_k33p_g01ng}

* **Writeup：**

把合法 $(a,b)$ 全跑一遍，搜 `XSWCTF{` 子串：

```python
from math import gcd

c = 'Hqgd meyyqmmcd, az oce gdq dqghati vram tcvq, ko cbh kgyratq zatgbbo zqbbatvc oced rgthm. A tqnqd vdemvqh kchqdt kgvrqkgvaym, mc A qtydolvqhqnqdovrati wavr ko pqbcnqh gzzatq kgyratq pqzcdq A bqzv. Vrq sqo am ictqwavr kq, pev rctqmvbo, av hcqm tcv kgvvqd keyr. Rqdq am ko bgmv kqmmgiq,gth vrq mqydqv oce wgtv am rahhqt atmahq: FMWYVZ{ydolv0_am_34mo_gm_o0e_st0w_je5v_s33l_i01ti} Az oce kgtgiqh vc dqgh vram zgd, oce gbdqgho cwtvrq kgyratq. Vdqgv rqd wqbb, mrq ctbo rgm vrdqq rethdqh gth vwqbnq sqomgtowgo. Zgdqwqbb, gth wqbyckq vc vrq ybep cz ybgmmaygb ydolvcidglro.'

def dec(a, b, s):
    inv = pow(a, -1, 26)
    out = []
    for ch in s:
        if "A" <= ch <= "Z":
            out.append(chr(ord("A") + inv * (ord(ch) - ord("A") - b) % 26))
        elif "a" <= ch <= "z":
            out.append(chr(ord("a") + inv * (ord(ch) - ord("a") - b) % 26))
        else:
            out.append(ch)
    return "".join(out)

for a in range(1, 26):
    if gcd(a, 26) != 1:
        continue
    for b in range(26):
        m = dec(a, b, c)
        if "XSWCTF{" in m:
            print(f"a: {a}")
            print(f"b: {b}")
            print(f"m: {m}")

# 算出来 a = 9，b = 6
```

