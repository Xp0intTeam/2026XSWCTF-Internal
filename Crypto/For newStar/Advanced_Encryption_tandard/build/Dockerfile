FROM ubuntu:24.04 AS builder

RUN apt update && apt --no-install-recommends install -y gcc gcc-multilib
COPY src/chall.c /chall.c
RUN gcc /chall.c -o /chall -Ofast

# Use `challenge-base`
FROM ghcr.io/gzctf/challenge-base/socat:alpine

RUN chown -R ctf /home/ctf
RUN chmod -R 750 /home/ctf
WORKDIR /home/ctf
COPY --chmod=500 --chown=ctf src/init.sh ./init.sh
COPY --from=builder /lib64/ld-linux-x86-64.so.2 /lib64/
COPY --from=builder /lib/x86_64-linux-gnu/libc.so.6 /lib/x86_64-linux-gnu/
COPY --from=builder --chmod=500 --chown=ctf /chall ./advanced_encryption_tandard_2

USER ctf
CMD [ "./init.sh" ]
EXPOSE 1337
