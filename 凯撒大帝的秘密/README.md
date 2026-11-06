

\- \*\*题目名称：\*\* 凯撒的秘密



\- \*\*题目类型：\*\* Crypto



\- \*\*题目难度：\*\* 容易



\- \*\*出题人：\*\* XXX



\- \*\*考点：\*\*

&#x20; 1. 凯撒密码（Caesar Cipher）

&#x20; 2. 字母移位加密与解密

&#x20; 3. Python 脚本暴力枚举



\- \*\*描述：\*\*



&#x20; 凯撒大帝留下了一段神秘的密文，据说其中隐藏着通往密码学世界的第一把钥匙。



&#x20; 传说，凯撒喜欢通过移动字母的位置来传递秘密。你能破解这段密文，找到隐藏的 flag 吗？



&#x20; `EZDJAM{d31jvt3\_a0\_jyfwa0}`



\- \*\*flag：\*\*



&#x20; `XSWCTF{w31com3\_t0\_crypt0}`



\- \*\*Writeup：\*\*



&#x20; 本题考查凯撒密码。通过将字母在字母表中移动固定的位置进行加密。



&#x20; 由于题目没有给出偏移量，可以使用 Python 枚举全部 26 种可能的偏移量。



&#x20; ```python

&#x20; cipher = "EZDJAM{d31jvt3\_a0\_jyfwa0}"



&#x20; for shift in range(26):

&#x20;     result = ""

&#x20;     for c in cipher:

&#x20;         if 'a' <= c <= 'z':

&#x20;             result += chr((ord(c) - ord('a') - shift) % 26 + ord('a'))

&#x20;         elif 'A' <= c <= 'Z':

&#x20;             result += chr((ord(c) - ord('A') - shift) % 26 + ord('A'))

&#x20;         else:

&#x20;             result += c



&#x20;     print(f"Shift {shift:2d}: {result}")

&#x20; ```



&#x20; 当偏移量为 `7` 时，得到：



&#x20; ```text

&#x20; Shift  7: XSWCTF{w31com3\_t0\_crypt0}

&#x20; ```



&#x20; 最终得到 flag：



&#x20; `XSWCTF{w31com3\_t0\_crypt0}`



