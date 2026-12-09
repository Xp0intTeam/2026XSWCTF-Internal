#!/bin/sh
# 入口脚本：把平台注入的 Flag 落到容器文件系统，再降权启动应用。
# 平台（GZCTF 等）以环境变量下发动态 Flag；本脚本把它写成普通文件，
# 应用本身不读取该环境变量，Flag 只能通过模板来源的文件读取拿到。
set -e

flag="${GZCTF_FLAG:-${FLAG:-}}"

write_flag() {
    target="$1"
    [ -n "$flag" ] || return 1
    chmod 0644 "$target" 2>/dev/null || true
    printf '%s\n' "$flag" >"$target" 2>/dev/null || return 1
    chmod 0444 "$target" 2>/dev/null || true
    echo "entrypoint: flag written to $target" >&2
    return 0
}

if [ -n "$flag" ]; then
    write_flag "${FLAG_FILE:-/flag.txt}" \
        || write_flag /data/flag.txt \
        || echo "entrypoint: 无法写入 Flag 文件，请挂载可写目录或设置 FLAG_FILE" >&2
else
    echo "entrypoint: 未检测到 GZCTF_FLAG / FLAG 环境变量" >&2
fi

# Flag 落盘后不再保留在环境变量里，避免被 /proc/self/environ 一起读走。
unset GZCTF_FLAG FLAG

if [ "$(id -u)" = "0" ]; then
    if command -v setpriv >/dev/null 2>&1; then
        exec setpriv --reuid=10001 --regid=10001 --clear-groups "$@"
    fi
    echo "entrypoint: 未找到 setpriv，继续以 root 运行（不建议）" >&2
fi
exec "$@"
