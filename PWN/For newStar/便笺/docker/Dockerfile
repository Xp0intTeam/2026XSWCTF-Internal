# 部署镜像（bytepad / memo3）
# 关键：用 ubuntu:22.04 + 直跑（不 chroot），这样容器内的 mmap 布局与选手本地
# Ubuntu 22.04 直跑完全一致 —— exp 里 l_addr 的偏移（0x2160）两端通用。
# 之前用 confine:alpine + chroot 时，libc 紧贴 ld.so，偏移会变成 0x22e160。
#
# 构建上下文 = 本文件所在目录 (docker/)：
#   docker build -t memo3:latest docker/

FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends socat && \
    rm -rf /var/lib/apt/lists/* && \
    useradd -m -u 1000 ctf

WORKDIR /home/ctf

# 与附件逐字节一致的 glibc 2.35-0ubuntu3.15（就放在系统默认路径，和选手机器同构）
COPY src/libc.so.6            /lib/x86_64-linux-gnu/libc.so.6
COPY src/ld-linux-x86-64.so.2 /lib64/ld-linux-x86-64.so.2

COPY src/pwn ./pwn
RUN chmod 755 ./pwn

# 启动脚本：动态 flag + socat（容器内端口 70；不要写 EXPOSE）
COPY src/start.sh /start.sh
RUN chmod 755 /start.sh
ENTRYPOINT ["/start.sh"]
