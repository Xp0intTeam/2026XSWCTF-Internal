* **题目名称：** PyVault

* **题目类型：** REVERSE

* **题目难度：** 入门

* **出题人：** c_lby

* **考点：**

1. PyInstaller 打包识别与提取(pyinstxtractor)

1. pyc 反编译 / 字节码与常量分析

1. RC4 流密码的对称性,密文用同一密钥再加密一次即得明文


* **描述：** 听说 Python 4 里内置了一个密码保险箱,输入正确的密码就能打开。可惜密码和钥匙一起弄丢了——不过锁还在,不是吗?（纯属虚构）

* **flag：** 静态 XSWCTF{Py1nst4ll3r_1s_E4sy_Rc4_1s_E4sy_T00}

* **解题路径：**


1. 运行 `python4.exe` 为密码校验程序;`strings` 可见 `_MEIPASS`、`Cannot open PyInstaller archive` 等 PyInstaller 特征

1. `python -m pyinstxtractor_ng python4.exe` 提取出入口脚本 `python4.pyc`

1. 反编译(pycdc / pylingual.io)或 `strings` / `marshal+dis` 读常量,还原逻辑:标准 RC4,`KEY = base64("UHlJbnN0NGxsZXI=")` 即 `PyInst4ller`,密文为 hex 串 `3f4a...aaac`,校验 `rc4(KEY, 输入) == CIPHER`

1. RC4 对称:用同一 KEY 对 CIPHER 再加密一次得 flag,运行 exp.py 输出 `XSWCTF{Py1nst4ll3r_1s_E4sy_Rc4_1s_E4sy_T00}`

* **其他**

  附件: `player/python4.exe`(Windows x64 / PyInstaller 6.3 onefile / Python 3.12 / 约 7.6 MB),分发时可压缩为 `python4.zip`

  静态附件题,无需部署环境;换 flag 用 `src/make_flag.py` 重新生成 KEY/CIPHER 粘进 `src/python4.py`,再跑 `src/build.bat` 重打包
