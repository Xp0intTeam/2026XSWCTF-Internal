#!/usr/bin/env bash
# Build a custom Godot 4.5.1 Android release template with the PCK AES-256 key.
# The key is read from keys/pck.key or PCK_KEY_FILE; it is never written to
# the template source tree.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${GODOT_SRC:-}"
KEY_FILE="${PCK_KEY_FILE:-$ROOT/keys/pck.key}"
ARCH="${ARCH:-arm64}"
JOBS="${JOBS:-$(nproc)}"

[[ -n "$SRC" ]] || { echo "Set GODOT_SRC to the Godot source tree" >&2; exit 1; }
[[ -f "$SRC/SConstruct" ]] || { echo "Godot source not found: $SRC" >&2; exit 1; }
[[ -f "$KEY_FILE" ]] || { echo "PCK key not found: $KEY_FILE" >&2; exit 1; }

export ANDROID_HOME="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
[[ -n "$ANDROID_HOME" ]] || { echo "Set ANDROID_HOME or ANDROID_SDK_ROOT" >&2; exit 1; }
export JAVA_HOME="${JAVA_HOME:-${JAVA_HOME_17:-}}"
[[ -n "$JAVA_HOME" ]] || { echo "Set JAVA_HOME" >&2; exit 1; }
unset NoDefaultCurrentDirectoryInExePath 2>/dev/null || true
export SCRIPT_AES256_ENCRYPTION_KEY="$(tr -d '\r\n' < "$KEY_FILE")"

cd "$SRC"
echo "Building Android template: arch=$ARCH jobs=$JOBS"
scons platform=android target=template_release "arch=$ARCH" \
    generate_android_binaries=yes -j"$JOBS"

if [[ ! -f bin/android_source.zip ]]; then
    echo "android_source.zip missing; running Gradle generateGodotTemplates"
    (cd platform/android/java && ./gradlew generateGodotTemplates --no-daemon)
fi

ls -lh bin/android_source.zip bin/android_release.apk 2>/dev/null || true
