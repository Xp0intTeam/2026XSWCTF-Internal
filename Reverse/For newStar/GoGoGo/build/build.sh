#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

DEFAULT_FLAG='flag{7h3_G0ph3r_Kn0w$_Y0ur_$3cr37$!!!}'
FLAG="$DEFAULT_FLAG"
OUT="../player/challenge"

usage() {
    cat <<EOF
Usage: $0 [options]

Build the Linux x86-64 challenge binary.

Options:
  --flag 'flag{...}'   final flag; must be flag{ + 32 printable ASCII (0x21..0x7e) + }
                       default: $DEFAULT_FLAG
  --out PATH           output path (default: ../player/challenge, relative to build/)
  -h, --help           show this help

Outputs:
  the patched ELF at --out
  regenerated src/constants.go and src/strings_gen.go for the selected flag
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --flag)
            if [ $# -lt 2 ]; then echo "missing value for --flag" >&2; exit 1; fi
            FLAG="$2"; shift 2 ;;
        --out)
            if [ $# -lt 2 ]; then echo "missing value for --out" >&2; exit 1; fi
            OUT="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown argument: $1" >&2; usage >&2; exit 1 ;;
    esac
done

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) default_python=python ;;
    *)                    default_python=python3 ;;
esac
PYTHON="${PYTHON:-$default_python}"

# Validate the full flag and extract the 32-byte body.
BODY="$("$PYTHON" - "$FLAG" <<'PY'
import re
import sys

flag = sys.argv[1]
match = re.fullmatch(r"flag\{([\x21-\x7e]{32})\}", flag)
if not match:
    print("flag must be exactly flag{ + 32 printable ASCII (0x21..0x7e) + }",
          file=sys.stderr)
    sys.exit(1)
sys.stdout.write(match.group(1))
PY
)"

# Regenerate algorithm constants/target and sealed strings for this flag.
"$PYTHON" scripts/gen_constants.py --body "$BODY"
"$PYTHON" scripts/gen_strings.py

# V2 build: static, stripped, trimmed.
rm -f challenge.raw
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -C src -trimpath -buildvcs=false -ldflags="-s -w" \
    -o ../challenge.raw .

# Post-link metadata lie + decoy magic.
mkdir -p "$(dirname "$OUT")"
"$PYTHON" scripts/apply_pclntab_lie.py challenge.raw "$OUT" \
    --header-lie --scramble-names --scramble-files --drop-section \
    --scrub-section-name --decoy-magic 0xed8d5a5e
rm -f challenge.raw
chmod +x "$OUT" 2>/dev/null || true

echo "wrote $OUT"
if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$OUT"
fi
