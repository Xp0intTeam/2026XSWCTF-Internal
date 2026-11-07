#!/usr/bin/env bash
# Container startup:
#   1. generate CA + server + operator certificates
#   2. start the TLS vault server
#   3. run the operator client under gdb and dump it at the menu prompt
#   4. sanitize the core and xz-compress it; unauthenticated clients get it
set -euo pipefail

RUNTIME="${VAULT_RUNTIME:-/var/lib/vault}"
PORT="${VAULT_PORT:-4433}"
SETUP_PORT="${VAULT_SETUP_PORT:-4443}"
JAVA_BIN="${JAVA_BIN:-$(command -v java)}"
GDB_BIN="${GDB_BIN:-$(command -v gdb)}"
GEN_CERTS="${GEN_CERTS:-/opt/gen_certs.sh}"
SERVER_PY="${SERVER_PY:-/opt/server.py}"
CLIENT_JAR="${CLIENT_JAR:-/opt/vault/client.jar}"
DUMP_GDB="${DUMP_GDB:-/opt/dump.gdb}"
SANITIZE="${SANITIZE:-/opt/sanitize_core.py}"
# The CTF platform may inject the flag as LILCTF_FLAG, GZCTF_FLAG or FLAG,
# or plant it in /home/ctf/flag (the recommended pwn entrypoint's location).
# Resolve it here and strip it from this shell's environment so the operator
# client and gdb never inherit it.
if [ -n "${LILCTF_FLAG:-}" ]; then
    VAULT_FLAG="$LILCTF_FLAG"
elif [ -n "${GZCTF_FLAG:-}" ]; then
    VAULT_FLAG="$GZCTF_FLAG"
elif [ -n "${FLAG:-}" ]; then
    VAULT_FLAG="$FLAG"
elif [ -r /home/ctf/flag ]; then
    VAULT_FLAG="$(cat /home/ctf/flag)"
else
    VAULT_FLAG='XSWCTF{!!!!_FLAG_ERROR_ASK_ADMIN_!!!!}'
fi
unset LILCTF_FLAG GZCTF_FLAG FLAG

log() { printf '[entrypoint] %s\n' "$*"; }

mkdir -p "$RUNTIME"
if [ -r /proc/sys/kernel/yama/ptrace_scope ]; then
    scope="$(cat /proc/sys/kernel/yama/ptrace_scope)"
    if [ "$scope" -gt 1 ]; then
        log "warning: kernel.yama.ptrace_scope=$scope may block the coredump"
    fi
fi
"$GEN_CERTS" "$RUNTIME"

# --- operator-only vault (loopback, for the client) ----------------------
# The public port stays closed until the core is packaged, so a successful
# connection means the crash image is actually available.  The operator client
# connects here and never sees the public listener.
env -u FLAG python3 -u "$SERVER_PY" --runtime "$RUNTIME" --staging \
    --bind 127.0.0.1 --port "$SETUP_PORT" \
    >"$RUNTIME/server-setup.log" 2>&1 &
SETUP_PID=$!

for _ in $(seq 1 300); do
    if grep -q 'listening on' "$RUNTIME/server-setup.log" 2>/dev/null; then
        break
    fi
    if ! kill -0 "$SETUP_PID" 2>/dev/null; then
        log "setup server exited during startup"
        cat "$RUNTIME/server-setup.log" >&2 || true
        exit 1
    fi
    sleep 0.1
done

# --- operator client, dumped at the first stdin read ---------------------
FIFO="$RUNTIME/stdin.fifo"
rm -f "$FIFO"
mkfifo "$FIFO"
chmod 600 "$FIFO"
exec 9<>"$FIFO" # keep the write side open so the client blocks instead of EOFing

env -u FLAG -u VAULT_KEYSTORE_PASS \
    VAULT_CORE_OUT="$RUNTIME/core.gdb" \
    "$GDB_BIN" -q -batch -x "$DUMP_GDB" --args "$JAVA_BIN" \
    -Xcomp -Xms24m -Xmx48m -Xss1m -XX:+UseSerialGC \
    -XX:MaxMetaspaceSize=128m -XX:CompressedClassSpaceSize=32m \
    -XX:ReservedCodeCacheSize=128m -XX:ActiveProcessorCount=1 \
    -XX:-UsePerfData -XX:TieredStopAtLevel=1 \
    -jar "$CLIENT_JAR" \
    --host 127.0.0.1 --port "$SETUP_PORT" \
    --keystore "$RUNTIME/client.p12" --ca "$RUNTIME/ca.crt" \
    <"$FIFO" >"$RUNTIME/client.log" 2>&1 &
GDB_PID=$!

# Exercise the client's FLAG/proof path before the dump.  The setup vault is
# in staging mode and refuses the flag; the compiled proof() (including its
# domain/tag) ends up in the JIT code cache, and gdb dumps on the next read.
printf 'FLAG\n' >&9
log "sent staging FLAG; waiting for the post-FLAG dump"

for _ in $(seq 1 1800); do
    if [ -s "$RUNTIME/core.gdb" ]; then
        break
    fi
    if ! kill -0 "$GDB_PID" 2>/dev/null; then
        break
    fi
    sleep 0.1
done

if [ ! -s "$RUNTIME/core.gdb" ]; then
    kill "$GDB_PID" 2>/dev/null || true
fi
wait "$GDB_PID" 2>/dev/null || true
exec 9>&-
rm -f "$FIFO"

# The operator client is gone; the loopback listener is no longer needed.
kill "$SETUP_PID" 2>/dev/null || true
wait "$SETUP_PID" 2>/dev/null || true

if [ ! -s "$RUNTIME/core.gdb" ]; then
    log "coredump was not produced"
    tail -n 80 "$RUNTIME/client.log" >&2 || true
    exit 1
fi

# Make sure the flag did not hitch a ride on the client's environment.
# Flush the freshly written core first, then scan it through a read-only mmap:
# this keeps the check from adding dirty/anon pressure at a tight memory limit.
sync "$RUNTIME/core.gdb"
if python3 - "$VAULT_FLAG" "$RUNTIME/core.gdb" <<'PY'
import mmap
import sys

flag = sys.argv[1].encode("utf-8")
path = sys.argv[2]
with open(path, "rb") as handle:
    with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        sys.exit(0 if data.find(flag) >= 0 else 1)
PY
then
    log "refusing to serve the coredump: flag found in client memory"
    exit 1
fi

# --- sanitize and publish -------------------------------------------------
python3 "$SANITIZE" "$RUNTIME/core.gdb"
xz -6 -T1 -c "$RUNTIME/core.gdb" >"$RUNTIME/core.xz.tmp"
mv "$RUNTIME/core.xz.tmp" "$RUNTIME/core.xz"
rm -f "$RUNTIME/core.gdb"

# --- public vault (players) ----------------------------------------------
# Bind the platform-visible port only now, after core.xz exists.
FLAG="$VAULT_FLAG" python3 -u "$SERVER_PY" --runtime "$RUNTIME" \
    --bind 0.0.0.0 --port "$PORT" \
    >"$RUNTIME/server.log" 2>&1 &
SERVER_PID=$!

for _ in $(seq 1 300); do
    if grep -q 'listening on' "$RUNTIME/server.log" 2>/dev/null; then
        break
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
        log "public server exited during startup"
        cat "$RUNTIME/server.log" >&2 || true
        exit 1
    fi
    sleep 0.1
done

log "coredump ready: $(stat -c%s "$RUNTIME/core.xz") compressed bytes"

trap 'kill ${SERVER_PID:-} ${SETUP_PID:-} 2>/dev/null || true' TERM INT
wait "$SERVER_PID"
