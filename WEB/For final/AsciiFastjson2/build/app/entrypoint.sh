#!/bin/sh
set -e

if [ -n "${GZCTF_FLAG:-}" ]; then
    printf '%s\n' "$GZCTF_FLAG" > /flag 2>/dev/null || echo "[!] cannot write /flag" >&2
else
    echo "[!] GZCTF_FLAG is empty; starting without a flag (test container?)" >&2
    : > /flag 2>/dev/null || true
fi

exec java -jar /app/app.jar
