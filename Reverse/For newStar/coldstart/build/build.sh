#!/usr/bin/env bash
set -euo pipefail

BUILD="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$BUILD/generate_zips.py" "$@"
