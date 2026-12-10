#!/bin/bash
# Batch-generate per-flag attachments, in the spirit of WheresMyCode's build.sh.
#
# Each variant gets a fresh random flag (flag{<26 alnum>}) and a fresh random
# 64-bit seed; the XOR keystream is derived from the seed with SplitMix64 for
# the whole message (no cycle). The compiled binary is stripped, then xz -9e
# compressed and saved under
#   ../flags/<flag>          (attachment, no extension)
#
# Usage: ./batch_gen.sh [count]
set -euo pipefail
cd "$(dirname "$0")"

COUNT="${1:-1}"
case "$COUNT" in
    ''|*[!0-9]*) echo "usage: $0 [count]" >&2; exit 1 ;;
esac

mkdir -p ../flags

WORK="$(mktemp -d "$PWD/.batch.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

for ((i = 1; i <= COUNT; i++)); do
    FLAG="$(python3 - <<'PY'
import secrets
import string

alphabet = string.ascii_letters + string.digits
print("flag{" + "".join(secrets.choice(alphabet) for _ in range(26)) + "}")
PY
)"

    SEED="$(python3 - <<'PY'
import secrets
print(secrets.token_hex(8))
PY
)"

    python3 gen_keydata.py "$FLAG" "$SEED" > "$WORK/Generated.hs"
    cp challenge.hs reserve.c "$WORK/"

    ( cd "$WORK" && ghc -g0 -O0 -rtsopts=none -o challenge challenge.hs reserve.c >/dev/null )
    strip "$WORK/challenge"

    if ! out="$("$WORK/challenge" <<< "$FLAG")"; then
        echo "[!] $FLAG: binary rejected its own flag" >&2
        exit 1
    fi
    case "$out" in
        *Correct*) ;;
        *) echo "[!] $FLAG: unexpected output: $out" >&2; exit 1 ;;
    esac

    xz -9e -c "$WORK/challenge" > "../flags/$FLAG"

    echo "[$i/$COUNT] $FLAG"
done
