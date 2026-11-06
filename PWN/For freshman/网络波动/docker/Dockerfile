# 编译: Ubuntu 22.04 / gcc 11.4 / glibc 2.35（二进制需要 GLIBC_2.34）
# 刻意关掉 Canary 与 PIE，把重点放在“检查逻辑本身”上；NX 保留（打 ret2win 即可，不需要 shellcode）
# 启动: src/start.sh —— 注入 flag 到 /home/ctf/flag（chroot 后即 /flag），再 socat 起 chroot /home/ctf ./pwn
#
# 构建上下文 = 本文件所在目录 (docker/)：
#   docker build -t kale:latest docker/

# glibc 2.35 来源：仓库里不再放 libc/ld，直接从官方便携镜像取，避免和附件版本漂移
FROM ubuntu:22.04 AS glibc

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

# 2) glibc 2.35：加载器 + libc（从 ubuntu:22.04 阶段取，版本与题目二进制一致）
COPY --from=glibc /lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 /home/ctf/lib64/ld-linux-x86-64.so.2
COPY --from=glibc /lib/x86_64-linux-gnu/libc.so.6             /home/ctf/lib/x86_64-linux-gnu/libc.so.6
RUN chmod 755 /home/ctf/lib64/ld-linux-x86-64.so.2 && chmod 644 /home/ctf/lib/x86_64-linux-gnu/libc.so.6

# 3) 题目二进制（No PIE / No Canary / NX / Partial RELRO）
COPY src/pwn ./pwn
RUN chmod 755 ./pwn

# 4) 启动脚本：动态 flag + socat（容器内端口 70；不要写 EXPOSE）
COPY src/start.sh /start.sh
RUN chmod 755 /start.sh
ENTRYPOINT ["/start.sh"]
