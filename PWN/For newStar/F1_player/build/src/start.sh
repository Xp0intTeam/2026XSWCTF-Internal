#!/bin/sh

if [ "$LILCTF_FLAG" ]; then
    INSERT_FLAG="$LILCTF_FLAG"
    unset LILCTF_FLAG
elif [ "$GZCTF_FLAG" ]; then
    INSERT_FLAG="$GZCTF_FLAG"
    unset GZCTF_FLAG
elif [ "$FLAG" ]; then
    INSERT_FLAG="$FLAG"
    unset FLAG
else
    INSERT_FLAG="XSWCTF{!!!!_FLAG_ERROR_ASK_ADMIN_!!!!}"
fi

echo -n $INSERT_FLAG > /home/ctf/flag
INSERT_FLAG=""
chmod 400 /home/ctf/flag

socat -T60 TCP-LISTEN:7000,reuseaddr,fork EXEC:"/usr/sbin/chroot /home/ctf ./pwn",stderr
