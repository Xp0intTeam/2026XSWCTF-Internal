#!/usr/bin/env python3
"""Official solution for the "perfectScore" challenge (bastet rip-off).

What the binary does, reversed from player/attachment:

  * Ui::HandleHighScores() asks for a name as usual, but only looks at it when
    the score is exactly 0x1388 (5000 points) -- an immediate in the comparison
    in the (inlined) ChampionCheck().
  * The name is zero padded to 64 bytes, encrypted with ChaCha20
    (EVP_chacha20 => 32 byte key, 16 byte iv) and compared byte by byte against
    kSecretCiphertext.
  * key and iv are stored masked byte by byte:

        blob[i] ^ mask[i % 8] ^ ((salt + i * 0x1d) & 0xff)

    where the mask is 8 bytes of constant, salt = score & 0xff for the key and
    (score >> 8) & 0xff for the iv. So the key material can only be unmasked
    with the right score -- patching the score to anything else gives garbage.

  => unmask key/iv with the score, then chacha20-decrypt kSecretCiphertext:
     that is the flag, no need to actually score 5000 points.

The handout is upx packed, so it has to be unpacked before it can be searched
(or debugged); this script unpacks a throwaway copy for the offset check.

usage: ./exp.py [secret_data.h] [../player/attachment]
"""

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

ROLL = 0x1d


def load_image(path):
    """the handout is upx packed, so unpack a copy before searching it"""
    image = path.read_bytes()
    if b"UPX!" not in image[:0x10000]:
        return image
    print("%s is upx packed, searching an unpacked copy" % path)
    tmp = pathlib.Path(tempfile.mkdtemp()) / path.name
    shutil.copyfile(path, tmp)
    try:
        subprocess.run(["upx", "-d", str(tmp)], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as problem:
        print("  could not unpack it (%s)" % problem)
        print("  run 'upx -d %s' yourself if you want the offsets" % path)
        return None
    return tmp.read_bytes()


def parse_header(path):
    """pulls the arrays and the #defines back out of secret_data.h"""
    text = path.read_text()

    def define(name):
        return int(re.search(r"#define\s+%s\s+(\S+)" % name, text).group(1), 0)

    arrays = {}
    for name, size, body in re.findall(
            r"unsigned char\s+(\w+)\[(\d+)\]\s*=\s*\{([^}]*)\}", text):
        data = bytes(int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]{2})", body))
        assert len(data) == int(size), name
        arrays[name] = data
    return define("SECRET_LEN"), define("SECRET_TARGET_SCORE"), arrays


def unmask(blob, mask, salt):
    return bytes(b ^ mask[i % len(mask)] ^ ((salt + i * ROLL) & 0xff)
                 for i, b in enumerate(blob))


def main():
    here = pathlib.Path(__file__).resolve().parent
    header = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here / "secret_data.h"
    binary = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else here / "../player/attachment"

    length, score, arrays = parse_header(header)

    # 1. the stored blobs really are in the shipped binary
    image = load_image(binary)
    if image is None:
        print("blob offsets : not checked")
    else:
        for name in ("kSecretCiphertext", "kSecretKey", "kSecretIv", "kSecretMask"):
            offset = image.find(arrays[name])
            print("%-18s %s" % (name, "at file offset 0x%x" % offset if offset >= 0
                                else "not stored verbatim (folded into the code)"))

    # 2. the score unmasks the key material
    key = unmask(arrays["kSecretKey"], arrays["kSecretMask"], score & 0xff)
    iv = unmask(arrays["kSecretIv"], arrays["kSecretMask"], (score >> 8) & 0xff)
    print("\nscore  : 0x%04x (%d)" % (score, score))
    print("key    : %s" % key.hex())
    print("iv     : %s" % iv.hex())

    # 3. decrypt the stored ciphertext instead of scoring 5000 points
    plain = Cipher(algorithms.ChaCha20(key, iv), mode=None) \
        .decryptor().update(arrays["kSecretCiphertext"])
    flag = plain.split(b"\x00")[0].decode()

    # 4. and confirm it is the name the game would have accepted
    candidate = flag.encode().ljust(length, b"\x00")
    check = Cipher(algorithms.ChaCha20(key, iv), mode=None) \
        .encryptor().update(candidate)
    assert check == arrays["kSecretCiphertext"], "round trip failed"

    print("flag   : %s" % flag)

    sidecar = header.parent / "secret.json"
    if sidecar.exists():
        assert json.loads(sidecar.read_text())["flag"] == flag, "sidecar mismatch"
        print("(matches secret.json)")


if __name__ == "__main__":
    main()
