#!/bin/bash
set -e
cd "$(dirname "$0")"

touch config.h
truncate --size 0 config.h

echo generating key and flag
FLAG="flag{$(LC_ALL=C tr -dc A-Za-z0-9 </dev/urandom | head -c 58)}"
KEY=$(head -c 16 /dev/urandom | xxd -p -c4 | sed 's/^/0x/; s/$/,/' | tr -d '\n ')
echo "#define GEN_KEY {$KEY}" | tee -a config.h
echo "#define GEN_FLAG \"$FLAG\"" | tee -a config.h

echo generating ciphertext
clang-22 -o gen_enc gen_enc.c
echo "#define GEN_ENC $(./gen_enc)" | tee -a config.h
rm -f gen_enc

echo generating challenge binary: ../flags/$FLAG
mkdir -p ../flags
clang-22 -O3 -march=diamondrapids -Wall -Wextra -o "../flags/$FLAG" verifier.c
strip "../flags/$FLAG"

echo verifying challenge binary under intel sde
SDE=$(ls -d "$HOME"/tools/sde/sde-external-*/sde 2>/dev/null | tail -1)
if [ -z "$SDE" ]; then
	echo "intel sde not found, cannot run a diamondrapids/APX binary on this machine" >&2
	exit 1
fi
"$SDE" -dmr -- "../flags/$FLAG" <<< "$FLAG"
