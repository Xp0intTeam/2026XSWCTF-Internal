#!/bin/bash
# Builds the "perfectScore" challenge.
#
# Generates the secret data (flag -> chacha20 -> ciphertext in the binary),
# compiles the patched Bastet, strips it and drops the player handout in
# ../player/attachment. A copy of the handout named after the flag is left in
# flags/.
#
# usage: ./build.sh ['flag{...}'] [--upx]
#
#   'flag{...}'  use a fixed flag instead of a random one
#   --upx        pack the handout with upx (players have to unpack it first)

set -e
cd "$(dirname "$0")"

FLAG=""

echo "== generating the secret data"
if [ -n "$FLAG" ]; then
  python3 gen_secret.py --flag "$FLAG"
else
  python3 gen_secret.py
fi

FLAG=$(python3 -c 'import json;print(json.load(open("secret.json"))["flag"])')

echo "== regenerating dependencies"
make depend

echo "== building"
make clean
make bastet

echo "== stripping the handout"
mkdir -p ../player flags
cp bastet ../player/attachment
strip ../player/attachment
command -v strip-nondeterminism >/dev/null && strip-nondeterminism ../player/attachment || true

echo "== packing the handout"
upx --best --lzma ../player/attachment >/dev/null
command -v strip-nondeterminism >/dev/null && strip-nondeterminism ../player/attachment || true

cp ../player/attachment "flags/${FLAG}"

ls -l ../player/attachment
echo
echo "flag: ${FLAG}"
