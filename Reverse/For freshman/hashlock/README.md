* **题目名称：** hashlock

* **题目类型：** REVERSE

* **题目难度：** 入门

* **出题人：** c_lby

* **考点：**

1. 逆向识别 SHA256(由 K 常量表 0x428a2f98... 认出算法)与链式校验结构

1. 单向哈希：expected 表里只有哈希值，明文无法被逆出来

1. 逐字节比对 + 链式依赖 → 按位爆破(每个位置只有 256 种候选字节，必须从第 0 字节起顺序推进)

* **描述：** 都说哈希不可逆——可谁规定非要逆着来？

* **flag：** 静态（`flag{br3ak_1t_byt3_by_byt3}`，serial 本身即 flag）

* **解题路径：**

1. 拖入 IDA/Ghidra，由字符串 "serial:" 定位 main，进入校验函数 check

1. 识别出 SHA256 实现（K 常量表 0x428a2f98、0x71374491... 一眼可辨），梳理出链式校验逻辑：`state = SHA256(state || input[i])[:4]`，逐字节与 expected[i] 比对，不匹配立即返回 0（提前退出），全部匹配后再要求 `input[FLAG_LEN] == '\0'`

1. 从 .rodata 提取初始 IV（"XSWC"）和 expected 表（27 行 × 4 字节，IDA 中跟 check 里 memcmp 的第二个参数即可定位）

1. SHA256 单向，静态分析拿不到明文；但每个位置只有 256 种候选：从第 0 字节起逐位枚举 0~255，`SHA256(state || c)[:4] == expected[i]` 者即正确字节，链式推进恢复完整 flag

1. 跑一遍二进制输入恢复出的 serial 拿到 Correct 确认，serial 即 flag
