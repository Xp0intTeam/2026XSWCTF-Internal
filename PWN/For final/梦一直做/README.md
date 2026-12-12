- 题目名称：梦一直做

- 题目类型： PWN

- 题目难度： 中等

- 出题人： fuguang

- 考点：

    1.栈上越界写：Record 只校验上界，num2=0 时写 s-8，覆盖 Record 的返回地址

    2.越界读：Recall(0) 读同一槽 s-8，泄 main+0x8f 得 PIE 基址

    3.my_read 复用：它既是菜单输入函数，又能当读原语——把 Record 返回地址改成 my_read(+0x1261) 后直接读入 ROP，链尾再 ret 回 my_read 读第二轮

    4.ret2libc：puts@got 泄 libc，system 拿 shell 读 /flag

- 描述：无

- flag： 动态

- 解题路径：
    1.Recall(0) 读 s-8，泄 PIE 基址
    2.Record(0) 把返回地址改成 my_read+0x1261，my_read 读入第一段 ROP：pop rdi; puts@got; puts@plt; my_read
    3.puts 泄 libc 后链尾跳回 my_read，复用同一函数读入第二段：pop rdi; /bin/sh; system，cat /flag

- 其他
    - 保护：PIE + NX + Canary + Full RELRO，not stripped
    - my_read 一次只 read(0, buf, 0x70) 且返回 strtoll，故可直接当"读 0x70 字节"的原语反复用
    - 镜像内 glibc 与 player/ 下 libc.so.6 逐字节一致（2.35-0ubuntu3.15）

- 镜像命名(私有仓): 115.231.235.113:40001/xswctf2026/dream-notebook:v1

- 暴露端口：70
