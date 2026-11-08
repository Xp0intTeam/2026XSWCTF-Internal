#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
(cd app && mvn -q -DskipTests package)
docker compose build
