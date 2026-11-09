#!/bin/sh
set -eu

FLAG="${GZCTF_FLAG:-}"
[ -n "$FLAG" ] || FLAG='flag{local_test_not_a_real_flag}'
printf '%s\n' "$FLAG" > /app/target/flag.txt
chown player:player /app/target/flag.txt
chmod 400 /app/target/flag.txt
unset GZCTF_FLAG

su-exec player env -i \
  PATH=/usr/local/bin:/usr/bin:/bin HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
  TARGET_HOST=127.0.0.1 TARGET_PORT=8000 \
  python /app/target/target.py &

exec su-exec waf env \
  PATH=/usr/local/bin:/usr/bin:/bin HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
  WAF_HOST=0.0.0.0 WAF_PORT=8080 WAF_TARGET=http://127.0.0.1:8000 \
  python /app/waf/jevwaf.py
