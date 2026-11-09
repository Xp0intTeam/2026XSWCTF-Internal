#!/bin/bash
set -e

# 首次启动时建表并写入初始数据；数据库已存在则什么都不做
php /var/www/html/app/install.php

# ── 动态 flag ──────────────────────────────────────────────
# GZCTF 会给每个实例注入 GZCTF_FLAG，这里把它落到 /flag。
# 本地自己跑的时候用 FLAG 代替（两个都认，GZCTF_FLAG 优先）。
FLAG_VALUE="${GZCTF_FLAG:-${FLAG:-}}"

if [ -n "$FLAG_VALUE" ]; then
    printf '%s' "$FLAG_VALUE" > /flag
    chmod 644 /flag
    # 写完从环境里抹掉，避免它留在进程环境里被读到
    # （phpinfo / getenv / /proc/self/environ 之类）
    unset GZCTF_FLAG FLAG
fi
# ──────────────────────────────────────────────────────────

# 确保运行时可写
chown -R www-data:www-data /var/www/html/app/data /var/www/html/public/uploads 2>/dev/null || true

exec "$@"
