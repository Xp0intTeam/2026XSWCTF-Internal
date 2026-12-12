FROM ghcr.io/gzctf/challenge-base/confine:alpine

# 1) chroot 内的最小根文件系统：musl 静态 sh（给 system("/bin/sh") 用）+ 常用命令 + 设备节点
RUN mkdir -p /home/ctf/bin /home/ctf/lib /home/ctf/lib64 /home/ctf/dev && \
    cp -L /lib/ld-musl-x86_64.so.1 /lib/libc.musl-x86_64.so.1 /home/ctf/lib/ && \
    cp -L /bin/base64 /bin/sh /bin/ls /bin/cat /home/ctf/bin/ && \
    mknod /home/ctf/dev/null    c 1 3 && \
    mknod /home/ctf/dev/zero    c 1 5 && \
    mknod /home/ctf/dev/random  c 1 8 && \
    mknod /home/ctf/dev/urandom c 1 9 && \
    chmod 666 /home/ctf/dev/*

WORKDIR /home/ctf

# 2) glibc 2.35：加载器 + libc（与 attachments/ 中发给选手的文件逐字节一致）
COPY src/ld-linux-x86-64.so.2 /home/ctf/lib64/
COPY src/libc.so.6            /home/ctf/lib/x86_64-linux-gnu/

# 3) 题目二进制（PIE / Full RELRO / Canary / NX，not stripped 仅便于本地调试）
COPY src/pwn ./pwn
RUN chmod 755 ./pwn

# 4) 启动脚本：动态 flag + socat（容器内端口 70；不要写 EXPOSE）
COPY src/start.sh /start.sh
RUN chmod 755 /start.sh
ENTRYPOINT ["/start.sh"]
