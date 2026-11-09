#!/bin/bash
set -eu

# The platform must inject the per-instance flag. Refuse to start without it
# so a misconfigured deployment cannot expose a shared fallback flag.
if [ -z "${GZCTF_FLAG:-}" ]; then
    echo "[-] GZCTF_FLAG is not set; refusing to start." >&2
    exit 1
fi

printf '%s\n' "$GZCTF_FLAG" > /flag
chown root:root /flag
chmod 444 /flag

unset GZCTF_FLAG

echo "[+] Starting socat challenge server on port 9999..."
exec socat TCP-LISTEN:9999,bind=0.0.0.0,reuseaddr,fork \
    EXEC:"/home/ctf/start.sh",su=ctf,pty,stderr,setsid,sigint,sane
