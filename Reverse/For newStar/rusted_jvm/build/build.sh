#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -x "$ROOT/.toolchain/cargo/bin/cargo" ]]; then
    export RUSTUP_HOME="$ROOT/.toolchain/rustup"
    export CARGO_HOME="$ROOT/.toolchain/cargo"
    export PATH="$ROOT/.toolchain/cargo/bin:$PATH"
fi
export CARGO_JVM_BACKEND_PATH="$ROOT/vendor/rustc_codegen_jvm"

command -v java >/dev/null 2>&1 || {
    echo "error: java not found; install a JDK 8+ first" >&2
    exit 1
}
command -v cargo-jvm >/dev/null 2>&1 || {
    echo "error: cargo-jvm not found; run ./setup.sh first" >&2
    exit 1
}
[[ -d "$ROOT/vendor/rustc_codegen_jvm" ]] || {
    echo "error: backend checkout missing; run ./setup.sh first" >&2
    exit 1
}

python3 "$ROOT/build/tools/build_one.py" "$@"

echo
echo "verifying the static solve against the packaged handout..."
python3 "$ROOT/build/tools/solve.py" "$ROOT/player/attachment.zip"
