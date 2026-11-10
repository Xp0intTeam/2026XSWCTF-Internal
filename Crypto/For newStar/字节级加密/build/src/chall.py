from string import ascii_letters, digits, punctuation
from gmssl.sm4 import CryptSM4, SM4_ENCRYPT
from hashlib import sha3_256

ALLOW_CHARS = (ascii_letters + digits + punctuation).encode() + b" \t\n"
FLAG_PLACEHOLDER = b"{{ FLAG_PLACEHOLDER }}"

with open("./flag", "rb") as file:
    flag = file.readline().strip()
with open("a_practical_tutorial_in_English.md", "rb") as file:
    tutorial = file.read()
    assert FLAG_PLACEHOLDER in tutorial
    tutorial = tutorial.replace(FLAG_PLACEHOLDER, flag)
assert all(c in ALLOW_CHARS for c in tutorial)
crypt = CryptSM4()
crypt.set_key(sha3_256(tutorial).digest()[:16], SM4_ENCRYPT)
with open("a_practical_tutorial_in_English.md.encrypted", "wb") as file:
    file.write(b"".join(crypt.crypt_ecb(c.to_bytes()) for c in tutorial))
