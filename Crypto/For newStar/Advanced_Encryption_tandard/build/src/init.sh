#!/bin/sh

echo $GZCTF_FLAG > /home/ctf/flag
unset GZCTF_FLAG
socat TCP-LISTEN:1337,reuseaddr,fork EXEC:/home/ctf/advanced_encryption_tandard_2,stderr
