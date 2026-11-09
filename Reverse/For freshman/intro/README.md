# intro

# 题目信息

## 基本信息
- **题目名称**: intro
- **题目分类**: RE

## 题目描述

xor

## 知识点

异或

## 预期解

先 `file` 一下，是个没加壳也没 strip 的普通 ELF：

```
$ file challenge
challenge: ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, BuildID[sha1]=1f0ad924f014afc8ac9124904f87f1168aea6497, for GNU/Linux 3.2.0, not stripped
```

用 Ghidra 打开：

```c
printf("flag: ");
fflush(*(FILE **)PTR_stdout_00103fc8);
read(0,local_58,0x46);
do {
  local_58[lVar3] = local_58[lVar3] ^ "1LWFsWe4"[(uint)lVar3 & 7];
  lVar3 = lVar3 + 1;
} while (lVar3 != 0x46);
lVar3 = 0;
do {
  bVar1 = local_58[lVar3];
  bVar2 = (&enc)[lVar3];
  if (bVar1 != bVar2) {
    puts("try again");
    return 1;
  }
  lVar3 = lVar3 + 1;
} while (lVar3 != 0x46);
puts("correct");
```

1. `read(0, local_58, 0x46)` 读入 `0x46` = 70 字节；
2. 和 8 字节密钥循环异或，`& 7` 就是 `% 8`，密钥是 `1LWFsWe4`；
3. 再和密文数组 `enc` 逐字节比较，全对就 `correct`。

异或的逆运算就是它自己，所以把密文再和同一个密钥异或一次，就还原出明文了。

```python
key = b"1LWFsWe4"
enc = bytes([
    0x57, 0x20, 0x36, 0x21, 0x08, 0x24, 0x12, 0x05, 0x05, 0x1c, 0x1e, 0x23, 0x2a, 0x19,
    0x1f, 0x65, 0x47, 0x0b, 0x6e, 0x04, 0x06, 0x14, 0x34, 0x0c, 0x5c, 0x7f, 0x3d, 0x11,
    0x46, 0x63, 0x10, 0x45, 0x66, 0x1f, 0x23, 0x20, 0x4b, 0x22, 0x33, 0x0d, 0x54, 0x7f,
    0x3f, 0x20, 0x37, 0x34, 0x2e, 0x5d, 0x4b, 0x22, 0x04, 0x0a, 0x3c, 0x15, 0x3f, 0x6c,
    0x57, 0x0f, 0x20, 0x0a, 0x1d, 0x33, 0x2b, 0x00, 0x09, 0x00, 0x05, 0x2c, 0x02, 0x2a,
])
flag = bytes(c ^ key[i % 8] for i, c in enumerate(enc))
print(flag.decode())
```

跑出来就是 flag：

```
$ python3 solve.py
flag{sw14PIeYNzQvG9BuCQ8m3jW54uqWStf8uV9e3hfDcKiznSLOBZXfCwLndN48LRjq}
```

## Flag

`flag{sw14PIeYNzQvG9BuCQ8m3jW54uqWStf8uV9e3hfDcKiznSLOBZXfCwLndN48LRjq}`

