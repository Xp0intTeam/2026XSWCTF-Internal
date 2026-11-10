* **题目名称：** 字节级加密

* **题目类型：** Crypto

* **题目难度：** 普通

* **出题人：** LXl491214

* **考点：**

1. ECB模式的缺陷

2. 类单表置换密码的破解

* **描述：**

字节级加密，使您的文档永无泄漏之虞！

（使用 `HTTP GET` 方法访问实例入口以获得 `a_helpful_tutorial_in_English.md.encrypted`）

* **flag：** [CLEET]XSWCTF{every block wears the same ECB penguin suit, making the secret's outline exposed at a glance [TEAM_HASH]}

* **Writeup：**

可以发现，由于题中加密会把明文（`a_helpful_tutorial_in_English.md`）中相同的字节映射为密文（`a_helpful_tutorial_in_English.md.encrypted`）中相同的 $16$ 字节，把不同的明文字节映射为密文中不同的 $16$ 字节，因此明文文档的字符分布与密文中的相同。于是考虑将密文按 $16$ 字节分组，并统计不同组别的出现次数。考虑到文件名表明明文是一份英文 `Markdown` 文档，于是推测密文中出现次数最多的组对应的明文为空格，并按照类似于破解破解单表置换密码的方式还原明文。还原部分明文后可以发现明文是一份 `Python` 教程，据此可进一步加速解密的过程。解密完成后即可在明文中找到 `flag`。