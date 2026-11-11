- 题目名称：便笺 (bytepad)

- 题目类型： PWN

- 题目难度： 困难

- 出题人： fuguang

- 考点：

    1. 越界读写的 6 字节原语（peek / poke），从 mmap 区读到 libc 的 link_map
    2. 错位写 6 字节改 link_map.l_addr，把未绑定的 __stack_chk_fail 解析成别的符号
    3. canary 被踩触发 ret2dlresolve，ROP 拿 shell 读 /flag

- 描述：无

- flag： 动态

- 解题路径：
    1. 用 peek 从便笺偏移处读 6 字节，泄 libc 基址（Ubuntu 22.04 直跑，l_addr 偏移 0x2160）
    2. 用 poke 按 6 字节窗口错位改写 link_map.l_addr
    3. 溢出砸 canary → __stack_chk_fail 走伪解析跳到栈上 ROP → cat /flag

- 其他
    - 保护：PIE + NX + Canary + Partial RELRO（-z lazy，惰性绑定是这条链的前提）
    - 镜像内 glibc 与 player/ 下的 libc.so.6 逐字节一致（2.35-0ubuntu3.15）

- 镜像命名(私有仓): 115.231.235.113:40001/xswctf2026/memo3-bytepad:v1

- 暴露端口：70
