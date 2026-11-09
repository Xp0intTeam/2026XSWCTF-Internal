#!/bin/sh
# start.sh — 未来道具研究所 (GZCTF 动态 flag 注入 + 服务拉起)
set -e

# ---------- GZCTF 平台动态 flag ----------
if [ "$LILCTF_FLAG" ]; then
    INSERT_FLAG="$LILCTF_FLAG"
    unset LILCTF_FLAG
elif [ "$GZCTF_FLAG" ]; then
    INSERT_FLAG="$GZCTF_FLAG"
    unset GZCTF_FLAG
elif [ "$FLAG" ]; then
    INSERT_FLAG="$FLAG"
    unset FLAG
else
    INSERT_FLAG="flag{El_Psy_Kongroo_1.048596_Steins_Gate}"
fi

echo -n "$INSERT_FLAG" > /app/flag
INSERT_FLAG=""
chmod 400 /app/flag
echo "[start.sh] flag 已收束至 /app/flag (400)"

# ---------- 研究所内部总线 (仅 127.0.0.1:18830, 由网关对外) ----------
mosquitto_passwd -c -b /app/mosquitto_passwd daru SuperHaker2010
chmod 644 /app/mosquitto_passwd
mosquitto -c /etc/mosquitto/conf.d/elpsy.conf -d
echo "[start.sh] 研究所总线已上线 (daru / SuperHaker2010)"

# ---------- 主控程序 (主控台 + 网关) ----------
exec python3 /app/src/pwn
