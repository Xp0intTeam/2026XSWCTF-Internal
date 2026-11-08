#!/usr/bin/env bash
# Export the encrypted release APK using the custom Android source template.
# Requires keys/pck.key, keys/dotgo-release.keystore and keys/release.pass.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GODOT="${GODOT_BIN:-$(command -v godot 2>/dev/null || true)}"
[[ -n "$GODOT" && -f "$GODOT" ]] || { echo "Set GODOT_BIN to the Godot executable" >&2; exit 1; }
PCK_KEY_FILE="${PCK_KEY_FILE:-$ROOT/keys/pck.key}"
KEYSTORE="${RELEASE_KEYSTORE:-$ROOT/keys/dotgo-release.keystore}"
PASS_FILE="${RELEASE_PASS_FILE:-$ROOT/keys/release.pass}"
OUT="${1:-$ROOT/build/DotGoCTF-release.apk}"

[[ -f "$PCK_KEY_FILE" ]] || { echo "PCK key missing: $PCK_KEY_FILE" >&2; exit 1; }
[[ -f "$KEYSTORE" ]] || { echo "Release keystore missing: $KEYSTORE" >&2; exit 1; }
[[ -f "$PASS_FILE" ]] || { echo "Release password missing: $PASS_FILE" >&2; exit 1; }

export GODOT_SCRIPT_ENCRYPTION_KEY="$(tr -d '\r\n' < "$PCK_KEY_FILE")"
KEYSTORE_WIN="$(cygpath -m "$KEYSTORE" 2>/dev/null || echo "$KEYSTORE")"
export GODOT_ANDROID_KEYSTORE_RELEASE_PATH="$KEYSTORE_WIN"
export GODOT_ANDROID_KEYSTORE_RELEASE_USER="${RELEASE_KEY_USER:-dotgo}"
export GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD="$(tr -d '\r\n' < "$PASS_FILE")"

mkdir -p "$(dirname "$OUT")"
cd "$ROOT"
"$GODOT" --headless --path . --install-android-build-template \
    --export-release "Android" "$OUT"

ls -lh "$OUT"
