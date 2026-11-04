#!/bin/bash
set -e
cd "$(dirname "$0")"

touch config.h
truncate --size 0 config.h

echo generating key and flag
FLAG="flag{$(LC_ALL=C tr -dc A-Za-z0-9 </dev/urandom | head -c 26)}"
echo "#define GEN_KEY \"$(LC_ALL=C tr -dc A-Za-z0-9 </dev/urandom | head -c 8)\"" | tee -a config.h
echo "#define GEN_FLAG \"$FLAG\"" | tee -a config.h
echo "#define GEN_FLAG_LEN ${#FLAG}" | tee -a config.h

echo generating the stack chain
clang -O1 -Wall -Wextra -o gen_chain gen_chain.c
./gen_chain > chain_data.inc
rm -f gen_chain

echo generating challenge binary: ../flags/$FLAG
mkdir -p ../flags ../player
clang -nostdlib -static -Wl,-no-pie -Wall -Wextra -o "../flags/$FLAG" verifier.S
strip "../flags/$FLAG"
cp "../flags/$FLAG" ../player/challenge

echo verifying challenge binary
"../flags/$FLAG" <<< "$FLAG"
