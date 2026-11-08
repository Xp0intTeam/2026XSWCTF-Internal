# -*- coding: utf-8 -*-
from Crypto.Util.number import getPrime, isPrime, getRandomNBitInteger, bytes_to_long, inverse
from math import gcd

FLAG = open("flag.txt", "rb").read()

def gen_prime(nbits, gbits):
    alpha = nbits // 2 - gbits
    g = getPrime(gbits)
    while True:
        a = getRandomNBitInteger(alpha)
        p = 2 * g * a + 1
        if not isPrime(p):
            continue
        while True:
            b = getRandomNBitInteger(alpha)
            q = 2 * g * b + 1
            h = 2 * g * a * b + a + b
            if isPrime(q) and isPrime(h) and gcd(a, b) == 1:
                break
        break
    return g, a, b, p, q

g, a, b, p, q = gen_prime(1024, 410)
N = p * q
lam = 2 * g * a * b               # lcm(p-1, q-1)

d = getRandomNBitInteger(182) | 1
e = inverse(d, lam)

m = bytes_to_long(FLAG)
c = pow(m, e, N)

print(f"N = {N}")
print(f"e = {e}")
print(f"c = {c}")
