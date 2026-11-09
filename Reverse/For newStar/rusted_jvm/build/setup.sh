#!/usr/bin/env bash
# Install a workspace-local Rust nightly, cargo-jvm, and the rustc_codegen_jvm
# backend. Nothing is installed system-wide.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLCHAIN="$ROOT/.toolchain"
BACKEND="$ROOT/vendor/rustc_codegen_jvm"

mkdir -p "$TOOLCHAIN" "$ROOT/vendor"

export RUSTUP_HOME="$TOOLCHAIN/rustup"
export CARGO_HOME="$TOOLCHAIN/cargo"
export PATH="$TOOLCHAIN/cargo/bin:$PATH"

if [[ ! -d "$BACKEND/.git" ]]; then
    echo "cloning rustc_codegen_jvm..."
    git clone --depth 1 https://github.com/IntegralPilot/rustc_codegen_jvm.git "$BACKEND"
fi

CHANNEL="$(sed -n 's/^channel = "\(.*\)"/\1/p' "$BACKEND/rust-toolchain.toml")"
if [[ -z "$CHANNEL" ]]; then
    echo "error: could not read the pinned channel from $BACKEND/rust-toolchain.toml" >&2
    exit 1
fi

if [[ ! -x "$TOOLCHAIN/cargo/bin/rustup" ]]; then
    if [[ ! -x "$TOOLCHAIN/rustup-init" ]]; then
        echo "downloading rustup-init..."
        curl -sSfL -o "$TOOLCHAIN/rustup-init" \
            https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init
        chmod +x "$TOOLCHAIN/rustup-init"
    fi
    "$TOOLCHAIN/rustup-init" -y --no-modify-path --profile minimal \
        --default-toolchain "$CHANNEL"
fi

rustup toolchain install "$CHANNEL" --profile minimal \
    --component rustc-dev --component rust-src --component llvm-tools-preview
rustup default "$CHANNEL"

if [[ ! -x "$TOOLCHAIN/cargo/bin/cargo-jvm" ]]; then
    cargo install --path "$BACKEND/cargo-jvm" --root "$TOOLCHAIN/cargo"
fi

cargo jvm setup --path "$BACKEND"
cargo jvm doctor >/dev/null 2>&1 || true
echo "setup complete."
