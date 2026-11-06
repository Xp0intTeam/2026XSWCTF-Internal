#!/bin/bash
set -eu

# Resolve dynamic flag
FLAG_VALUE="${GZCTF_FLAG:-${FLAG:-}}"
if [ -z "$FLAG_VALUE" ] && [ -f /flag ]; then
    FLAG_VALUE="$(cat /flag | tr -d '\r\n')"
fi
if [ -z "$FLAG_VALUE" ] || [ "$FLAG_VALUE" = "XSWCTF{placeholder_flag}" ]; then
    FLAG_VALUE="XSWCTF{$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n' 2>/dev/null || date +%s%N | md5sum | head -c 32)}"
fi
export FLAG="$FLAG_VALUE"
export GZCTF_FLAG="$FLAG_VALUE"

# Start dbmail-imapd in background
/opt/dbmail/start.sh &
DBMAIL_PID=$!

# Wait for IMAP backend to become ready
for i in $(seq 1 30); do
    if nc -z 127.0.0.1 10143 2>/dev/null; then
        break
    fi
    sleep 0.3
done

# Start webmail frontend on internal port 8001
export IMAP_HOST="127.0.0.1"
export IMAP_PORT="10143"
export WEBMAIL_PORT="8001"
export WEBMAIL_BIND="127.0.0.1"
python3 /app/app.py &
WEB_PID=$!

# Start HAProxy multiplexer on 0.0.0.0:8000
haproxy -f /etc/haproxy/haproxy.cfg &
HAPROXY_PID=$!

trap 'kill $DBMAIL_PID $WEB_PID $HAPROXY_PID 2>/dev/null || true' TERM INT

wait -n $DBMAIL_PID $WEB_PID $HAPROXY_PID
