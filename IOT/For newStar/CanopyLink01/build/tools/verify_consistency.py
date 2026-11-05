#!/usr/bin/env python3
"""Check the shipped OTA against current canonical values and firmware source."""
import hashlib
import hmac
import json
from pathlib import Path
import os
import subprocess
import tarfile
import tempfile

import generate_ota as G
import canonical as C

PKG = G.ROOT / "player" / "CanopyLink01-update.tar.gz"


def main():
    expected = {name: data for name, data, _ in G.build_files()}
    with tarfile.open(PKG, "r:gz") as tf:
        names = tf.getnames()
        actual = {name: tf.extractfile(name).read() for name in names}
    assert list(expected) == names, "OTA member list differs from generator"
    for name in names:
        assert actual[name] == expected[name], f"stale or modified OTA member: {name}"
    manifest = json.loads(actual["manifest.json"])
    assert set(manifest["files"]) == set(names) - {"manifest.json"}
    for name, meta in manifest["files"].items():
        assert meta["size"] == len(actual[name])
        assert meta["sha256"] == hashlib.sha256(actual[name]).hexdigest()
    elf = actual["rootfs/usr/libexec/diag-selftest"]
    assert elf.startswith(b"\x7fELF")
    assert C.KEY not in elf, "plaintext shared key leaked into ELF"
    assert not any("canonical.py" in n or "server.py" in n or "solve" in n for n in names)
    assert not any(b"flag{" in blob or b"XSWCTF{" in blob for blob in actual.values())
    with tempfile.TemporaryDirectory(prefix="cl01-check-") as tmp:
        exe = Path(tmp) / "diag-selftest"
        calibration = Path(tmp) / "calibration.dat"
        exe.write_bytes(elf)
        calibration.write_bytes(actual["rootfs/etc/canopylink/calibration.dat"])
        if os.name != "nt":
            exe.chmod(0o755)
            cmd = [str(exe), str(calibration)]
        else:
            cmd = ["wsl", "-e", "/lib64/ld-linux-x86-64.so.2",
                   G.linux_path(exe), G.linux_path(calibration)]
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        sample = hmac.digest(C.KEY, G.SAMPLE_SERIAL.encode() + b":" + G.SAMPLE_NONCE.to_bytes(4, "big"), "sha256")[:8]
        assert result.stdout.strip() == f"{G.SAMPLE_SERIAL} {G.SAMPLE_NONCE:08X} {sample.hex()}"
    print("PASS: OTA matches current canonical constants, firmware source and manifest")
    print("PASS: shipped ELF self-test matches server HMAC over sample input")
    print("PASS: stripped ELF has no plaintext key; OTA has no flag/solution")
    print("sha256:", hashlib.sha256(PKG.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
