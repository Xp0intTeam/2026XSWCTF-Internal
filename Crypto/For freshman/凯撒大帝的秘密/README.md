
- **题目名称：** 凯撒的秘密

- **题目类型：** Crypto

- **题目难度：** 容易

- **出题人：** XXX

- **考点：**
  1. 凯撒密码（Caesar Cipher）
  2. 字母移位加密与解密
  3. Python 脚本暴力枚举

- **描述：**

  凯撒大帝留下了一段神秘的密文，据说其中隐藏着通往密码学世界的第一把钥匙。

  传说，凯撒喜欢通过移动字母的位置来传递秘密。你能破解这段密文，找到隐藏的 flag 吗？

  `EZDJAM{d31jvt3_a0_jyfwa0}`

- **flag：**

  `XSWCTF{w31com3_t0_crypt0}`

- **Writeup：**

  本题考查凯撒密码。通过将字母在字母表中移动固定的位置进行加密。

  由于题目没有给出偏移量，可以使用 Python 枚举全部 26 种可能的偏移量。

  ```python
  cipher = "EZDJAM{d31jvt3_a0_jyfwa0}"

  for shift in range(26):
      result = ""
      for c in cipher:
          if 'a' <= c <= 'z':
              result += chr((ord(c) - ord('a') - shift) % 26 + ord('a'))
          elif 'A' <= c <= 'Z':
              result += chr((ord(c) - ord('A') - shift) % 26 + ord('A'))
          else:
              result += c

      print(f"Shift {shift:2d}: {result}")
  ```

  当偏移量为 `7` 时，得到：

  ```text
  Shift  7: XSWCTF{w31com3_t0_crypt0}
  ```

  最终得到 flag：

  `XSWCTF{w31com3_t0_crypt0}`
