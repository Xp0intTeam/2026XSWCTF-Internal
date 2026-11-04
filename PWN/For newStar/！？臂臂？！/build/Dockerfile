FROM ghcr.io/gzctf/challenge-base/confine:alpine

RUN mkdir -p /home/ctf/bin/ /home/ctf/lib/ /home/ctf/lib64/ && \
    cp -L /lib/ld-musl-x86_64.so.1 /lib/libc.musl-x86_64.so.1 /home/ctf/lib/ && \
    cp -L /bin/base64 /bin/sh /bin/ls /bin/cat /home/ctf/bin/ && \
    mkdir /home/ctf/dev && \
    mknod /home/ctf/dev/null c 1 3 && \
    mknod /home/ctf/dev/zero c 1 5 && \
    mknod /home/ctf/dev/random c 1 8 && \
    mknod /home/ctf/dev/urandom c 1 9 && \
    chmod 666 /home/ctf/dev/*

WORKDIR /home/ctf

COPY --chmod=755 src/pwn /home/ctf/pwn
COPY --chmod=755 src/qemu-aarch64-static /home/ctf/qemu-aarch64-static
COPY src/lib/ld-linux-aarch64.so.1 /home/ctf/lib/
COPY src/lib64/libc.so.6 /home/ctf/lib64/

# 改为经 chroot 内的静态 qemu 启动；qemu 6.2 在 guest 透传 exec 原生
# shell 结束后会崩溃 dump core，用 ulimit -c 0 禁掉（grep 校验防止基础镜像变更后静默失败）
RUN grep -q 'EXEC:"/chroot /home/ctf /pwn"' /init.sh && \
    sed -i 's|EXEC:"/chroot /home/ctf /pwn"|EXEC:"/chroot /home/ctf /qemu-aarch64-static /pwn"|' /init.sh && \
    sed -i "s|su ctf -c 'socat|su ctf -c 'ulimit -c 0; socat|" /init.sh && \
    grep -q 'ulimit -c 0; socat' /init.sh
