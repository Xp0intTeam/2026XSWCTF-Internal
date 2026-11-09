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
    INSERT_FLAG="XSWCTF{$(head -c 16 /dev/urandom | md5sum | cut -c1-32)}"
fi

echo -n "$INSERT_FLAG" > /flag
INSERT_FLAG=""
chown ctf:ctf /flag
chmod 400 /flag
ln -sf /flag /home/ctf/flag    # 兼容 cat /flag 和 cat /home/ctf/flag

cd /home/ctf
exec su ctf -c 'socat -T60 TCP-LISTEN:70,reuseaddr,fork EXEC:"./pwn",stderr'
