FROM python:3.12.16-alpine3.23

RUN apk add --no-cache socat \
    && adduser -D -H -s /sbin/nologin ctf

WORKDIR /app
COPY --chown=ctf:ctf task.py flag ./
COPY --chown=ctf:ctf --chmod=755 start.sh ./

USER ctf
EXPOSE 9999

ENTRYPOINT ["/app/start.sh"]
