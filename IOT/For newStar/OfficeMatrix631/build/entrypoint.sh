#!/bin/sh
set -eu

if [ -n "${GZCTF_FLAG:-}" ]; then
  challenge_flag=$GZCTF_FLAG
elif [ -n "${FLAG:-}" ]; then
  challenge_flag=$FLAG
else
  echo 'missing GZCTF_FLAG (or FLAG); refusing to start' >&2
  exit 1
fi

install -d -m 0750 -o root -g lp /run/ctf
umask 077
printf '%s' "$challenge_flag" > /run/ctf/flag
chown lp:lp /run/ctf/flag
chmod 0400 /run/ctf/flag
unset challenge_flag GZCTF_FLAG FLAG

install -d -m 0770 -o lp -g lp /results /resetctl
install -d -m 0755 /run/cups /run/nginx /var/spool/cups /var/log/cups /var/cache/cups

/usr/sbin/cupsd -f &
cups_pid=$!

if [ -f /etc/cups/ppd/OfficeMatrix.ppd ]; then
  REUSE_PPD=1 /usr/local/sbin/init-printer.sh
else
  rm -f /results/* 2>/dev/null || true
  /usr/local/sbin/init-printer.sh
fi

rm -f /resetctl/request /resetctl/done /resetctl/.request.tmp 2>/dev/null || true
/usr/local/sbin/reset-watch.sh &
reset_pid=$!
gosu lp:lp python3 -B /usr/local/lib/office-matrix/preview.py &
preview_pid=$!

cleanup() {
  kill "$cups_pid" "$reset_pid" "$preview_pid" "${nginx_pid:-}" 2>/dev/null || true
  wait "$cups_pid" "$reset_pid" "$preview_pid" "${nginx_pid:-}" 2>/dev/null || true
}
trap cleanup EXIT TERM INT
nginx -g 'daemon off;' &
nginx_pid=$!
wait "$nginx_pid"
