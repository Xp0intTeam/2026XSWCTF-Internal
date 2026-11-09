#!/bin/sh
# CanopyLink 01 入口：只从 GZCTF_FLAG 取动态 flag，缺失或超长即明确失败。
# flag 只写入 /run/ctf/flag（仅服务进程可读），随后从环境变量移除，
# 然后以非特权用户 gateway 启动服务。
set -eu

if [ -z "${GZCTF_FLAG:-}" ]; then
    echo 'missing GZCTF_FLAG; refusing to start' >&2
    exit 1
fi

flag_bytes=$(printf '%s' "$GZCTF_FLAG" | wc -c)
if [ "$flag_bytes" -gt 240 ]; then
    echo "GZCTF_FLAG too long (${flag_bytes} bytes, max 240); refusing to start" >&2
    exit 1
fi

umask 077
install -d -m 0755 /run/ctf
printf '%s' "$GZCTF_FLAG" > /run/ctf/flag
chown gateway:gateway /run/ctf/flag
chmod 0400 /run/ctf/flag
unset GZCTF_FLAG

exec /usr/bin/setpriv --reuid gateway --regid gateway --clear-groups -- \
    python3 -B /opt/canopylink/server.py
