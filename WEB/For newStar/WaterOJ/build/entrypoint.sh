#!/bin/bash
set -euo pipefail

FLAG_VALUE="${GZCTF_FLAG:-}"
[ -n "$FLAG_VALUE" ] || FLAG_VALUE="${FLAG:-}"
if [ -z "$FLAG_VALUE" ] && [ -f /flag ]; then
    FLAG_VALUE="$(head -n1 /flag)"
fi
if [ -z "$FLAG_VALUE" ]; then
    FLAG_VALUE="flag{$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
fi

install -d -m 0700 /root
printf '%s\n' "$FLAG_VALUE" > /root/flag
chown root:root /root/flag
chmod 600 /root/flag
unset FLAG_VALUE FLAG GZCTF_FLAG

install -d -o oj -g oj -m 0755 /var/lib/wateroj /var/lib/wateroj/store
install -d -o root -g root -m 0700 /var/cache/wateroj/cache
install -d -o root -g root -m 0755 /var/cache/wateroj/work

chown root:root /etc/cron.d/oj-cache
chmod 644 /etc/cron.d/oj-cache
cron

( umask 077
  exec setpriv --reuid=oj --regid=oj --clear-groups --inh-caps=-all \
      env -u GZCTF_FLAG -u FLAG node /app/src/index.js ) &
WEB_PID=$!

env -u GZCTF_FLAG -u FLAG node /app/src/judge/daemon.js &
JUDGE_PID=$!

trap 'kill $WEB_PID $JUDGE_PID 2>/dev/null || true' TERM INT

wait -n $WEB_PID $JUDGE_PID
