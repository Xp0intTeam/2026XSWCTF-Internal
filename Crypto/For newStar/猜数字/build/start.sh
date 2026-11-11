#!/bin/sh
set -eu

: "${GZCTF_FLAG:?GZCTF_FLAG is required}"
printf '%s\n' "$GZCTF_FLAG" > /app/flag

exec socat \
    TCP-LISTEN:9999,bind=0.0.0.0,reuseaddr,fork \
    'EXEC:python3 -u /app/task.py,stderr'
