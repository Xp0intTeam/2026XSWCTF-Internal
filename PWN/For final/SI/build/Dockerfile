FROM ubuntu:24.04 AS builder

COPY --chmod=755 lib/ld-linux-x86-64.so.2 /opt/ld-linux-x86-64.so.2
COPY --chmod=644 lib/libc.so.6 /opt/libc.so.6

FROM ghcr.io/gzctf/challenge-base/confine:alpine

RUN mkdir -p /home/ctf/bin/ /home/ctf/lib/ && \
    cp -L /lib/ld-musl-x86_64.so.1 /lib/libc.musl-x86_64.so.1 /home/ctf/lib/ && \
    cp -L /bin/base64 /bin/sh /bin/ls /bin/cat /home/ctf/bin/ && \
    mkdir /home/ctf/dev && \
    mknod /home/ctf/dev/null c 1 3 && \
    mknod /home/ctf/dev/zero c 1 5 && \
    mknod /home/ctf/dev/random c 1 8 && \
    mknod /home/ctf/dev/urandom c 1 9 && \
    chmod 666 /home/ctf/dev/*

WORKDIR /home/ctf

COPY --from=builder --chmod=755 /opt/ld-linux-x86-64.so.2 /home/ctf/lib64/ld-linux-x86-64.so.2
COPY --from=builder --chmod=644 /opt/libc.so.6 /home/ctf/lib/x86_64-linux-gnu/libc.so.6

RUN chmod 755 /home/ctf/lib/x86_64-linux-gnu /home/ctf/lib64

COPY --chmod=755 src/pwn ./pwn
