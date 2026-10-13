from gmpy2 import mpz, powmod, random_state, mpz_random
from Crypto.Util.number import getPrime
from os import urandom
from hashlib import sha3_512
from Crypto.Util.strxor import strxor

with open("flag", "rb") as file:
    flag = file.readline().strip()
assert len(flag) <= 112
gmpy2_random_state = random_state(int.from_bytes(urandom(256)))

padded_flag = flag + urandom(128 - len(flag))
l, r = padded_flag[:64], padded_flag[64:]
l = strxor(l, sha3_512(r).digest())
r = strxor(r, sha3_512(l).digest())
m = int.from_bytes(r + l, byteorder="little")
with open("ans.txt", "w") as file:
    file.write(str(m) + "\n")
p = mpz(getPrime(1024))
pM1, pM2 = p - mpz(1), p - mpz(2)
print(f"p = {hex(p)}")
g = mpz_random(gmpy2_random_state, p)
print(f"g = {hex(g)}")
for i in bin(m)[2:].rjust(1024, "0"):
    a, b = mpz_random(gmpy2_random_state, pM1), mpz_random(gmpy2_random_state, pM1)
    if i == "1":
        c = a * b % pM1
    else:
        c = mpz_random(gmpy2_random_state, pM2)
        c += c >= a * b % pM1
    x, y, z = powmod(g, a, p), powmod(g, b, p), powmod(g, c, p)
    print(f"{hex(x)}, {hex(y)}, {hex(z)}")
