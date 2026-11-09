#!/bin/sh
set -e
: "${GZCTF_FLAG:?GZCTF_FLAG is required}"
printf '%s\n' "$GZCTF_FLAG" > /flag

rand() { python3 -c 'import secrets; print(secrets.token_hex(16))'; }

export FLAG="$GZCTF_FLAG"
export AK="AKID$(rand)"
export SK="$(rand)"
export SESSION_TOKEN="$(rand)"
export TICKET_SECRET="$(rand)"
export SERVICE_TOKEN="$(rand)"

PORT=80 python3 /app/imds.py &
PORT=8081 python3 /app/sts.py &
PORT=8082 python3 /app/oss.py &

export PORT=8080
export OSS_URL="http://127.0.0.1:8082"
export STS_URL="http://127.0.0.1:8081"
export OSS_SERVICE_TOKEN="$SERVICE_TOKEN"
exec java -cp /app Main
