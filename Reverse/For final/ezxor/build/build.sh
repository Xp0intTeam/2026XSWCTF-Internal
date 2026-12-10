#!/bin/bash
set -e
cd "$(dirname "$0")"

rm -f challenge.hi challenge.o challenge Generated.hi Generated.o attachment.zip

ghc -g0 -O0 -rtsopts=none -o challenge challenge.hs reserve.c

strip challenge

zip -9 attachment.zip challenge
strip-nondeterminism attachment.zip

mkdir -p ../player
cp attachment.zip ../player/attachment.zip

if [ -f flag.txt ]; then
    if ./challenge < flag.txt | grep -q "Correct"; then
        echo "[+] verified"
    else
        echo "[!] verification failed" >&2
        exit 1
    fi
fi
