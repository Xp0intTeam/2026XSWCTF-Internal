#!/usr/bin/env python3
"""Make the three-file public player ZIP with fixed metadata."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PLAYER = ROOT / "player"
OUT = ROOT / "CanopyLink01-player.zip"
NAMES = ("README.md", "modbus_starter.py", "CanopyLink01-update.tar.gz")

with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    for name in NAMES:
        info = zipfile.ZipInfo(name, (2025, 3, 14, 9, 42, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        zf.writestr(info, (PLAYER / name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
print(OUT)
print("sha256:", hashlib.sha256(OUT.read_bytes()).hexdigest())
