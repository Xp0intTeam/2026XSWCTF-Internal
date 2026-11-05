#!/usr/bin/env python3
"""Build player OTA from canonical constants and a stripped Linux diagnostic ELF.

Requires Linux gcc and libssl headers; WSL is supported on Windows.
"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import hmac

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "build" / "src"))
import canonical as C  # noqa: E402

MTIME = 1700000000
VERSION = "3.0.0"
MASK = bytes((0x39, 0x72, 0x05, 0x61, 0x4B, 0x7E, 0x12, 0x3D,
              0x6A, 0x27, 0x55, 0x09, 0x71, 0x0C, 0x43, 0x5F))
SAMPLE_SERIAL = "CL01-0123ABCD"
SAMPLE_NONCE = 0x1B2C3D4E


def linux_path(path):
    if os.name != "nt":
        return str(path)
    return subprocess.check_output(["wsl", "-e", "wslpath", "-a", str(path)], text=True, encoding="utf-8").strip()


def build_elf():
    with tempfile.TemporaryDirectory(prefix="cl01-fw-") as tmp:
        output = Path(tmp) / "diag-selftest"
        cmd = ["gcc", "-O2", "-fno-ident", "-Wl,--build-id=none", "-s",
               "-o", linux_path(output), linux_path(ROOT / "build" / "tools" / "diag_selftest.c"), "-lcrypto"]
        if os.name == "nt":
            cmd = ["wsl", "-e"] + cmd
        subprocess.run(cmd, check=True)
        data = output.read_bytes()
    if not data.startswith(b"\x7fELF"):
        raise RuntimeError("diagnostic is not a Linux ELF")
    return data


def frame(tid, pdu):
    return (tid.to_bytes(2, "big") + b"\0\0" + (len(pdu) + 1).to_bytes(2, "big")
            + b"\x01" + pdu)


def build_files():
    if len(C.KEY) != 16 or C.RESP_LEN != 8:
        raise RuntimeError("diagnostic expects a 16-byte key and 8-byte response")
    blob = bytes(a ^ b for a, b in zip(C.KEY, MASK))
    msg = SAMPLE_SERIAL.encode() + b":" + SAMPLE_NONCE.to_bytes(4, "big")
    response = hmac.digest(C.KEY, msg, "sha256")[:C.RESP_LEN]
    elf = build_elf()

    regs = """# CanopyLink 01 holding-register extract, revision 3
# 0x0000 temperature x10; 0x0001 humidity x10
# 0x0100/0x0101 connection challenge, two words in wire order
# MEI object 0x80 contains the factory serial in ASCII.
# Maintenance register block is gated by a vendor request.
# The factory acceptance trace is in var/log/acceptance-042.log.
# The diagnostic self-test under usr/libexec uses etc/canopylink/calibration.dat.
# The first protected register is the payload byte length; following words are packed big-endian bytes.
""".encode()
    auth_tx = frame(0x2101, bytes([C.AUTH_FC]) + response)
    auth_rx = frame(0x2101, bytes([C.AUTH_FC, 0]))
    read_tx = frame(0x2102, bytes([C.FC_READ_HOLDING]) + C.WINDOW_ADDR.to_bytes(2, "big") + b"\x00\x03")
    read_rx = frame(0x2102, b"\x03\x06\x00\x04\x4f\x4b\x21\x21")
    log = ("CanopyLink 01 factory acceptance, station 042\n"
           f"serial={SAMPLE_SERIAL} challenge={SAMPLE_NONCE:08X}\n"
           "TX/RX are raw Modbus/TCP ADUs in hex. Auth is followed by a short block probe.\n"
           f"TX {auth_tx.hex(' ')}\nRX {auth_rx.hex(' ')}\n"
           f"TX {read_tx.hex(' ')}\nRX {read_rx.hex(' ')}\n").encode()
    version = f"CanopyLink 01\nFirmware {VERSION}\n".encode()
    files = [
        ("rootfs/etc/canopylink/registers.conf", regs, 0o644),
        ("rootfs/etc/canopylink/calibration.dat", blob, 0o600),
        ("rootfs/usr/libexec/diag-selftest", elf, 0o755),
        ("rootfs/var/log/acceptance-042.log", log, 0o644),
        ("rootfs/etc/canopylink/VERSION", version, 0o644),
    ]
    manifest = {
        "product": "CanopyLink 01 Greenhouse Gateway",
        "firmware_version": VERSION,
        "ota_format": "canopy-ota-v3",
        "files": {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                  for name, data, _ in files},
    }
    files.insert(0, ("manifest.json", json.dumps(manifest, indent=2, sort_keys=True).encode(), 0o644))
    return files


def main():
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tf:
        for name, data, mode in build_files():
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), mode, MTIME
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            tf.addfile(info, io.BytesIO(data))
    out = ROOT / "player" / "CanopyLink01-update.tar.gz"
    out.write_bytes(gzip.compress(raw.getvalue(), mtime=0))
    print(f"wrote {out}")
    print("sha256:", hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
