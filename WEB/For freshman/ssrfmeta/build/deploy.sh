#!/usr/bin/env bash
# LinkShot 部署脚本：GZCTF 动态 flag 版本。
# 必须提供 --gzctf-flag（或环境变量 GZCTF_FLAG），没有默认 flag。
# 每次运行会重新生成一套随机密钥，写入 .env；比赛进行中只想重启时用 --keep。
set -euo pipefail

cd "$(dirname "$0")"

ENV_FILE=".env"
KEEP=0
NO_START=0
GZCTF_FLAG_VALUE="${GZCTF_FLAG:-}"
RECORD=""
PUBLIC_HOST="${PUBLIC_HOST:-localhost}"
ACTION="up"
PURGE=0

die() { echo "error: $*" >&2; exit 1; }

usage() {
  cat <<'USAGE'
用法: ./deploy.sh --gzctf-flag <value> [选项]

必须提供 GZCTF 动态 flag（--gzctf-flag 或环境变量 GZCTF_FLAG）。
每次运行会重新生成 AK/SK、SESSION_TOKEN、TICKET_SECRET，覆盖 .env，
构建并启动容器，等待 web 就绪，然后打印入口和 flag。

选项:
  --gzctf-flag <value>  GZCTF 动态 flag，写入 .env 的 GZCTF_FLAG
  --keep              复用现有 .env，不重新生成（.env 不存在会报错）
  --no-start          只生成 .env，不启动容器
  --record <path>     额外写一份 instance.json（flag、密钥、入口）
  --host <host>       输出与 instance.json 中使用的对外地址，默认 localhost
  --down              停止并移除容器
  --purge             与 --down 一起用，同时删除网络
  -h, --help          显示帮助
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --gzctf-flag) [ $# -ge 2 ] || die "--gzctf-flag 需要参数"; GZCTF_FLAG_VALUE="$2"; shift 2 ;;
    --keep)     KEEP=1; shift ;;
    --no-start) NO_START=1; shift ;;
    --record)   [ $# -ge 2 ] || die "--record 需要参数"; RECORD="$2"; shift 2 ;;
    --host)     [ $# -ge 2 ] || die "--host 需要参数"; PUBLIC_HOST="$2"; shift 2 ;;
    --down)     ACTION="down"; shift ;;
    --purge)    ACTION="down"; PURGE=1; shift ;;
    -h|--help)  usage; exit 0 ;;
    *)          die "未知参数: $1" ;;
  esac
done

command -v docker >/dev/null 2>&1 || die "未找到 docker"
docker compose version >/dev/null 2>&1 || die "docker compose 不可用"

if [ "$ACTION" = "down" ]; then
  if [ "$PURGE" -eq 1 ]; then
    docker compose down -v
  else
    docker compose down
  fi
  echo "已停止。"
  exit 0
fi

if [ "$KEEP" -eq 1 ] && [ -n "$GZCTF_FLAG_VALUE" ]; then
  die "--keep 不能与 --gzctf-flag 同时使用"
fi

rand_hex() {
  local n="$1"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$n"
  else
    head -c "$n" /dev/urandom | od -An -tx1 | tr -d ' \n'
  fi
}

rand_b64() {
  local n="$1"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 "$n" | tr -d '\n'
  else
    head -c "$n" /dev/urandom | base64 | tr -d '\n'
  fi
}

env_get() {
  grep -E "^$1=" "$ENV_FILE" | tail -n1 | cut -d= -f2- || true
}

env_set() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  grep -v "^$key=" "$ENV_FILE" > "$tmp" || true
  printf '%s=%s\n' "$key" "$value" >> "$tmp"
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
  chmod 600 "$ENV_FILE" 2>/dev/null || true
}

report_mode() {
  local f="$1"
  local m
  m="$(stat -c '%a' "$f" 2>/dev/null || true)"
  [ -n "$m" ] || return 0
  if [ "${m: -1}" != "0" ]; then
    echo "  注意: $f 当前权限 $m，其他用户可读；Linux 上会自动设为 600，Windows/NTFS 请自行限制目录访问。"
  else
    echo "  $f 权限 $m"
  fi
}

if [ "$KEEP" -eq 1 ]; then
  [ -f "$ENV_FILE" ] || die "--keep 需要已存在的 .env"
  AK="$(env_get AK)"
  SK="$(env_get SK)"
  SESSION_TOKEN="$(env_get SESSION_TOKEN)"
  TICKET_SECRET="$(env_get TICKET_SECRET)"
  OSS_SERVICE_TOKEN="$(env_get OSS_SERVICE_TOKEN)"
  GZCTF_FLAG="$(env_get GZCTF_FLAG)"
  if [ -z "$AK" ] || [ -z "$SK" ] || [ -z "$SESSION_TOKEN" ] || [ -z "$TICKET_SECRET" ] || [ -z "$GZCTF_FLAG" ]; then
    die ".env 缺少必要变量；去掉 --keep 重新生成"
  fi
  if [ -z "$OSS_SERVICE_TOKEN" ]; then
    OSS_SERVICE_TOKEN="$(rand_hex 32)"
    env_set OSS_SERVICE_TOKEN "$OSS_SERVICE_TOKEN"
    echo "已生成 OSS_SERVICE_TOKEN"
  fi
  echo "复用现有 $ENV_FILE"
else
  [ -n "$GZCTF_FLAG_VALUE" ] || die "必须提供 --gzctf-flag（GZCTF 动态 flag）"
  if [ -f "$ENV_FILE" ]; then
    echo "重新生成 $ENV_FILE（旧值将被覆盖）"
  fi

  AK="AKID$(rand_hex 8)"
  SK="$(rand_hex 16)"
  SESSION_TOKEN="$(rand_b64 48)"
  TICKET_SECRET="$(rand_hex 32)"
  OSS_SERVICE_TOKEN="$(rand_hex 32)"
  GZCTF_FLAG="$GZCTF_FLAG_VALUE"

  umask 077
  cat > "$ENV_FILE" <<EOF
# 由 deploy.sh 于 $(date -u +%Y-%m-%dT%H:%M:%SZ) 生成
# 包含 flag 和全部密钥：不要提交到仓库，也不要发给选手
AK=$AK
SK=$SK
SESSION_TOKEN=$SESSION_TOKEN
TICKET_SECRET=$TICKET_SECRET
OSS_SERVICE_TOKEN=$OSS_SERVICE_TOKEN
GZCTF_FLAG=$GZCTF_FLAG
EOF
  chmod 600 "$ENV_FILE" 2>/dev/null || true
fi

if [ -n "$RECORD" ]; then
  esc() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
  cat > "$RECORD" <<EOF
{
  "flag": "$(esc "$GZCTF_FLAG")",
  "accessKeyId": "$(esc "$AK")",
  "secretAccessKey": "$(esc "$SK")",
  "ticketSecret": "$(esc "$TICKET_SECRET")",
  "web": "http://$PUBLIC_HOST:8080",
  "sts": "http://$PUBLIC_HOST:8080/sts",
  "oss": "http://$PUBLIC_HOST:8080/oss"
}
EOF
  chmod 600 "$RECORD" 2>/dev/null || true
  echo "已写入记录: $RECORD"
  report_mode "$RECORD"
fi

echo "flag: $GZCTF_FLAG"
if [ "$KEEP" -eq 1 ]; then
  echo "使用 $ENV_FILE"
else
  echo "已写入 $ENV_FILE"
fi
report_mode "$ENV_FILE"

if [ "$NO_START" -eq 1 ]; then
  echo "已按要求跳过启动。"
  exit 0
fi

docker compose up -d --build --force-recreate

if command -v curl >/dev/null 2>&1; then
  printf "等待 web 就绪"
  ready=0
  for _ in $(seq 1 60); do
    if curl -fsS --max-time 2 "http://${PUBLIC_HOST}:8080/health" >/dev/null 2>&1; then
      ready=1
      break
    fi
    printf "."
    sleep 1
  done
  echo
  [ "$ready" -eq 1 ] || die "web 未在 60 秒内就绪，请查看 docker compose logs web"
else
  sleep 5
fi

echo "入口:"
echo "  web  http://${PUBLIC_HOST}:8080"
echo "  sts  http://${PUBLIC_HOST}:8080/sts"
echo "  oss  http://${PUBLIC_HOST}:8080/oss"
