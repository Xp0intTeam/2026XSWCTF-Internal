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
COPY --chmod=777 src/index.html /home/ctf/index.html

# base init.sh serves stdin/stdout pwn via socat on 7000;
# this challenge is a self-listening HTTP server on 9999, so replace that line:
# keep stdin open so pwn's getchar() blocks forever; pwn binds 9999 itself
RUN sed -i 's#^su ctf.*#tail -f /dev/null | su ctf -c "/chroot /home/ctf /pwn"#' /init.sh