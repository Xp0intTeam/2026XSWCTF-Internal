# perfectScore

# 题目信息

## 基本信息
- **题目名称**: perfectScore
- **题目分类**: RE
- **题目附件**: `player/attachment`

## 题目描述

来打一把俄罗斯方块吧

## 知识点

upx、静态分析、常量/密钥混淆、ChaCha20（OpenSSL EVP）、优化后代码的阅读（unroll、向量化、常量折叠）

## 预期解

1. 附件先 `upx -d` 脱壳。脱完是一个 `static-pie` + stripped 的 Bastet（ncurses 俄罗斯方块）。跑起来菜单、游戏都正常，改动藏在游戏结束后的 `Ui::HandleHighScores`——用 `Congratulations! You got a high score` / `Please enter your name` 这两个字符串交叉引用就能直接跳到那里：原版只是弹窗问名字并写排行榜，这里在 `InputDialog` 之后多了一段逻辑。

2. 解密逻辑检查刚好为5000分

   ```c
   if (*(int *)(lStack_98 + 4) == 5000) {      // _points == 5000 ?
     ...
   }
   ```

   分数必须正好是 5000，才会去校验你填的名字；分数不对的话名字只是照常往排行榜里记，分不够排行榜也不收，不会有任何提示。

3. 往下看：名字被零填充到 64 字节，用 ChaCha20 OpenSSL EVP ，再和一个 64 字节常量逐字节比较。

4. key/iv 不是明文躺在 .rodata 里的：key 存成 32 字节 blob、iv 存成 16 字节 blob，另外有个 8 字节 mask 和 64 字节密文，四个数组挨着放在 .rodata 里。还原方式是

   ```
   blob[i] ^ mask[i % 8] ^ ((salt + i * 0x1d) & 0xff)
   ```

   其中 salt 来自分数：key 用 `score & 0xff`，iv 用 `(score >> 8) & 0xff`。也就是说必须先找到 0x1388 这个数才能还原 key/iv。

   源码里使用 `volatile` 强制保留在 `.rodata` ，防止被编译优化优化掉。

5. 手动提取 + 解密就行：

   - 四段数据在 .rodata 里是挨着放的（key blob 32B / iv blob 16B / 密文 64B / mask 8B）
     - key: `0x6c80a0`
     - iv: `0x6c80c0`
     - cipher: `0x6c80d0`
     - mask: `0x6c8110`
   - 把 key/iv/密文填进解密脚本，跑一遍就是 flag：

     ```python
     #!/usr/bin/env python3
     import struct

     KEY = bytes.fromhex("6b8d3b8f2f52367ade2ee3d09bda05cd34e5eea7b887b719c6faaca8e3f3adc8")
     IV  = bytes.fromhex("77d6ccffb12bd097756807d7d1ebbd35")
     CT  = bytes.fromhex("c7f0e22b804deccc2ec80fa183c861a39ee37248169c6ce5423e23a0bb1e0bc3cc07a5f2ecf3370760501de3e88b2f68eac476abf8179049625bd963d91050d3")

     CONST = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]

     def qr(s, a, b, c, d):
         s[a] = (s[a] + s[b]) & 0xffffffff; s[d] = ((s[d] ^ s[a]) << 16 | (s[d] ^ s[a]) >> 16) & 0xffffffff
         s[c] = (s[c] + s[d]) & 0xffffffff; s[b] = ((s[b] ^ s[c]) << 12 | (s[b] ^ s[c]) >> 20) & 0xffffffff
         s[a] = (s[a] + s[b]) & 0xffffffff; s[d] = ((s[d] ^ s[a]) << 8  | (s[d] ^ s[a]) >> 24) & 0xffffffff
         s[c] = (s[c] + s[d]) & 0xffffffff; s[b] = ((s[b] ^ s[c]) << 7  | (s[b] ^ s[c]) >> 25) & 0xffffffff

     def chacha20(key, iv, data):
         state = CONST + list(struct.unpack("<8I", key)) \
                 + [int.from_bytes(iv[:4], "little")] + list(struct.unpack("<3I", iv[4:]))
         out = bytearray()
         for off in range(0, len(data), 64):
             w = state[:]
             for _ in range(10):
                 qr(w, 0, 4,  8, 12); qr(w, 1, 5,  9, 13); qr(w, 2, 6, 10, 14); qr(w, 3, 7, 11, 15)
                 qr(w, 0, 5, 10, 15); qr(w, 1, 6, 11, 12); qr(w, 2, 7,  8, 13); qr(w, 3, 4,  9, 14)
             block = struct.pack("<16I", *[(w[i] + state[i]) & 0xffffffff for i in range(16)])
             out += bytes(a ^ b for a, b in zip(data[off:off + 64], block))
             state[12] = (state[12] + 1) & 0xffffffff
         return bytes(out)

     print(chacha20(KEY, IV, CT).split(b"\x00")[0].decode())
     ```

## 说明

- 题目基于 GPLv3 的 [Bastet](https://github.com/fph/bastet)，改造部分同样按 GPLv3 发布，许可证见 `build/LICENSE`。

## Flag

`flag{B5dtwpLm6m6QWb3OALFj7ieP0Jhs1lHxmOUyeV}`
