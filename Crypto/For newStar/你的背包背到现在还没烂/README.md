* **题目名称：**

* **题目类型：** Crypto

* **题目难度：** 中等 

* **出题人：** Baymax

* **考点：** 

1. 背包密码

2. 了解到LLL算法

* **描述：**
你的背包
背到现在还没烂
却成为我身体另一半
千金不换
它已熟悉我的汗
它是我肩膀上的指环

* **flag：** XSWCTF{B4ckp4ck_i5_H4lf_0f_M3}

* **Writeup：** 
  
造 (n+1)×(n+1) 矩阵 `L`：单位矩阵拼上权重列，最后一行收 `-c`。格 = `L` 的全部行向量整系数组合，而 flag 的 bit 向量 `x` 恰好是那个把尾列消零的组合系数：
```math
(x_1 \quad x_2 \quad \cdots \quad x_n \quad 1)
\begin{pmatrix}
1 & 0 & \cdots & 0 & b_1 \\
0 & 1 & \cdots & 0 & b_2 \\
\vdots & \vdots & \ddots & \vdots & \vdots \\
0 & 0 & \cdots & 1 & b_n \\
0 & 0 & \cdots & 0 & -c
\end{pmatrix}
= (x_1 \quad x_2 \quad \cdots \quad x_n \quad 0)
```
得到的 $x_1,x_2,...,x_n$对应的就是flag的每一个bit位

exp如下（用sagemath运行）：
```
b =
c = 
n = len(b)

L = matrix(ZZ, n + 1, n + 1)

for i in range(n):
    L[i, i] = 1
    L[i, n] = b[i]

L[-1, -1] = -c
res = L.LLL()
for v in res:
    if len(set(v[:-1])) < 3:    # 得到的向量中只有"0,1"
        print(v[:-1])
        flag = [str(i) for i in v[:-1]]
        break

from Crypto.Util.number import long_to_bytes
print(long_to_bytes(int("".join(flag), 2)))
```
