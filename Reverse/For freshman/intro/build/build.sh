#!/bin/bash
set -e
cd "$(dirname "$0")"

touch config.h
truncate --size 0 config.h

echo generating key and flag
FLAG="flag{$(LC_ALL=C tr -dc A-Za-z0-9 </dev/urandom | head -c 64)}"
echo "#define GEN_KEY \"$(LC_ALL=C tr -dc A-Za-z0-9 </dev/urandom | head -c 8)\"" | tee -a config.h
echo "#define GEN_FLAG \"$FLAG\"" | tee -a config.h

echo generating ciphertext
clang -o gen_enc gen_enc.c
echo "#define GEN_ENC $(./gen_enc)" | tee -a config.h
rm -f gen_enc

echo generating challenge binary: ../flags/$FLAG
mkdir -p ../flags
clang -O1 -Wall -Wextra -o "../flags/$FLAG" verifier.c

echo verifying challenge binary
"../flags/$FLAG" <<< "$FLAG"
