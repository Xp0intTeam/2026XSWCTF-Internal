#!/usr/bin/env python3
"""Static checks for the encrypted Android APK.

Checks that the sparse PCK index and exported GDScript are not plaintext and
that the GDExtension native libraries are packaged. Does not replace launching
the APK on a device, but catches accidental unencrypted exports.
"""
import hashlib
import math
import sys
import zipfile
from collections import Counter
from pathlib import Path


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: verify_encrypted_apk.py <apk> [plain-apk]", file=sys.stderr)
        return 2
    apk = Path(sys.argv[1])
    plain = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    failures = []

    with zipfile.ZipFile(apk) as z:
        names = set(z.namelist())
        print(f"APK: {apk} ({apk.stat().st_size} bytes)")
        print(f"SHA-256: {hashlib.sha256(apk.read_bytes()).hexdigest()}")
        print(f"entries: {len(names)}")

        if "assets/assets.sparsepck" not in names:
            failures.append("assets/assets.sparsepck missing")
        else:
            data = z.read("assets/assets.sparsepck")
            flags = int.from_bytes(data[20:24], "little") if len(data) >= 24 and data[:4] == b"GDPC" else 0
            print(f"assets.sparsepck: {len(data)} bytes, entropy={entropy(data):.2f}, flags=0x{flags:08x}")
            # The PCK header/magic is intentionally plaintext; the directory
            # (file names and info) is encrypted and sets PACK_DIR_ENCRYPTED.
            if not (flags & 1):
                failures.append("sparse PCK directory is not encrypted (PACK_DIR_ENCRYPTED unset)")
            if b"src/Main.gdc" in data or b"ChallengeDialog" in data:
                failures.append("sparse PCK directory leaks plaintext paths")

        gdcs = [n for n in names if n.endswith(".gdc")]
        print(f"exported .gdc files: {len(gdcs)}")
        if not gdcs:
            failures.append("no .gdc files found")
        for name in gdcs[:5]:
            data = z.read(name)
            markers = [m for m in (b"TARGET_SCORE", b"ChallengeBridge", b"Reach 999999", b"flag{") if m in data]
            print(f"  {name}: {len(data)} bytes, entropy={entropy(data):.2f}, markers={markers}")
            if markers:
                failures.append(f"{name} contains plaintext markers")

        if plain and plain.is_file():
            with zipfile.ZipFile(plain) as pz:
                for name in gdcs:
                    if name in pz.namelist():
                        same = z.read(name) == pz.read(name)
                        print(f"  compare {name} with plain APK: {'IDENTICAL' if same else 'different'}")
                        if same:
                            failures.append(f"{name} identical to plain APK")
                        break

        native = [n for n in names if n.endswith("/libchallenge.so")]
        print(f"libchallenge.so entries: {native}")
        if not native:
            failures.append("libchallenge native library missing")
        for abi in ("arm64-v8a", "x86_64"):
            if not any(f"lib/{abi}/" in n for n in native):
                failures.append(f"libchallenge missing for {abi}")

        gdext = [n for n in names if n.endswith(".gdextension")]
        print(f"GDExtension config entries: {gdext}")
        if not gdext:
            failures.append("challenge.gdextension config missing")

        java_bridge = [n for n in names if n.endswith(".dex") and b"ChallengeBridge" in z.read(n)]
        if java_bridge:
            failures.append(f"obsolete Java ChallengeBridge still present in {java_bridge}")

    if failures:
        print("ENCRYPTED_APK: FAIL")
        for f in failures:
            print("  -", f)
        return 1
    print("ENCRYPTED_APK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
