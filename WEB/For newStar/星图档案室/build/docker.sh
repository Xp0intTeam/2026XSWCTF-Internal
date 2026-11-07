#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

IMAGE="${IMAGE:-star-archive:latest}"
PORT="${PORT:-8000}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker not found" >&2
  exit 1
fi

if [[ -z "${GZ_FLAG:-}" ]]; then
  echo "GZ_FLAG is required, for example:" >&2
  echo "  GZ_FLAG='flag{...}' bash docker.sh" >&2
  exit 1
fi

docker build -t "$IMAGE" .
exec docker run --rm -p "${PORT}:8000" -e "GZ_FLAG=${GZ_FLAG}" "$IMAGE"
