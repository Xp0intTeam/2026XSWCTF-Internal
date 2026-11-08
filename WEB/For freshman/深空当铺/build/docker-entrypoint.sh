#!/bin/sh
set -eu

if [ -z "${GZCTF_FLAG:-}" ] && [ -z "${GZ_FLAG:-}" ]; then
  echo "GZCTF_FLAG or GZ_FLAG is required (inject a per-team flag)." >&2
  exit 1
fi

exec gunicorn \
  --bind "0.0.0.0:${PORT:-8766}" \
  --workers 1 \
  --threads 4 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile - \
  app:app
