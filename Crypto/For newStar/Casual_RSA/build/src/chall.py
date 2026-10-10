from gmpy2 import mpz, powmod
from os import urandom
from hashlib import sha512, sha3_512
from Crypto.Util.strxor import strxor

with open("flag", "rb") as file:
    flag = file.readline().strip()
assert len(flag) <= 224

e = 0x8000000000080001


def Hash(s: bytes):
    return sha512(s).digest() + sha3_512(s).digest()


padded_flag = flag + urandom(256 - len(flag))
l, r = padded_flag[:128], padded_flag[128:]
l = strxor(l, Hash(r))
r = strxor(r, Hash(l))
m = mpz(int.from_bytes(r + l, byteorder="little"))
print(f"e = {hex(e)}")
for i in range(16):
    n = mpz(int.from_bytes(urandom(100), byteorder="little"))
    c = powmod(m, e, n)
    print(f"{hex(n)}, {hex(c)}")
