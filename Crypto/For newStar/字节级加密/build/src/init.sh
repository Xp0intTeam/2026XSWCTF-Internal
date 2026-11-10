#!/bin/sh

cd /home/ctf
echo $GZCTF_FLAG > flag
unset GZCTF_FLAG
python3 chall.py && python3 app.py
