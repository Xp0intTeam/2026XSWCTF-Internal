#!/bin/sh
# GZCTF 平台容器启动时注入 GZCTF_FLAG;手动部署可用 GZ_FLAG
set -eu

FLAG="${GZCTF_FLAG:-${GZ_FLAG:-}}"
if [ -z "$FLAG" ]; then
    echo "[entrypoint] WARNING: GZCTF_FLAG not set, using placeholder" >&2
    FLAG='flag{GZCTF_FLAG_not_set}'
fi
printf '%s' "$FLAG" > /flag
chmod 644 /flag

exec "$@"
