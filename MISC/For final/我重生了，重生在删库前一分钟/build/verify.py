"""Organizer verification using manually read recovery cards from the released ZIP."""

import argparse
from contextlib import closing
import hmac
from pathlib import Path
import re
import sqlite3
import struct
import tempfile
from zipfile import ZipFile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def commits(wal: bytes) -> list[int]:
    magic, _, page_size = struct.unpack_from(">III", wal)
    if magic not in {0x377F0682, 0x377F0683} or not 512 <= page_size <= 65536:
        raise ValueError("Invalid WAL header")
    frame_size = page_size + 24
    if (len(wal) - 32) % frame_size:
        raise ValueError("Incomplete WAL frame")
    return [offset + frame_size for offset in range(32, len(wal), frame_size)
            if struct.unpack_from(">I", wal, offset + 4)[0]]


def view(path: Path, base: bytes, wal: bytes) -> tuple:
    path.write_bytes(base)
    if wal:
        path.with_name(path.name + "-wal").write_bytes(wal)
    with closing(sqlite3.connect(path)) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError(f"SQLite integrity check failed for {path.name}")
        return db.execute("""SELECT revision, session_id, sealed_record FROM desk_record
                             WHERE record_id='OPS-47'""").fetchone()


def unseal(key: bytes, sealed: str) -> bytes:
    nonce, data, tag = (bytes.fromhex(field) for field in sealed.split("."))
    return AESGCM(key).decrypt(nonce, data + tag, None)


def verify(zip_path: Path, key: bytes, rehearsal_key: bytes, flag_file: Path) -> None:
    flag = flag_file.read_text(encoding="utf-8-sig").strip().encode()
    expected_files = {"ops.log", "handover.txt", "desk.db", "desk.db-wal",
                      "Cache/bcache24.bmc", "Cache/bcache25.bmc"}
    with ZipFile(zip_path) as archive:
        if archive.testzip() or len(archive.namelist()) != len(expected_files) or set(archive.namelist()) != expected_files:
            raise RuntimeError("Invalid player ZIP contents")
        for name in expected_files:
            evidence = archive.read(name)
            if flag in evidence:
                raise RuntimeError(f"Plaintext answer found in {name}")
            # 恢复卡本来就应该携带密钥（那就是它存在的意义），
            # 只对数据库/日志做密钥泄漏检查。
            if name.startswith("Cache/"):
                continue
            if key.hex().encode() in evidence.lower():
                raise RuntimeError(f"Plaintext key found in {name}")
        base, wal = archive.read("desk.db"), archive.read("desk.db-wal")
        log = archive.read("ops.log").decode()

    incident = re.search(r"^22:17:09 event=commit record=OPS-47 revision=(\w+) session=RDP-(\w+)", log, re.M)
    if not incident:
        raise RuntimeError("Missing incident log")
    with tempfile.TemporaryDirectory() as directory:
        rows = [view(Path(directory) / f"view-{index}.db", base, wal[:end])
                for index, end in enumerate((0, *commits(wal)))]
    if [row[0] for row in rows] != ["R00", "R16", "R17", "R18"]:
        raise RuntimeError("Unexpected commit order")
    if rows[2][:2] != incident.groups() or rows[-1][2] is not None:
        raise RuntimeError("Incident does not match the SQLite timeline")

    r16, r17 = rows[1][2], rows[2][2]
    if r16.split(".")[0] == r17.split(".")[0]:
        raise RuntimeError("Duplicate nonce")
    if r17.encode() in wal:
        raise RuntimeError("R17 sealed record is contiguous in the WAL (carving bypass)")
    if len(r17) <= 4200:
        raise RuntimeError("R17 sealed record fits in a single page; history recovery not required")
    if unseal(key, r16).decode() != "预检完成。正式记录仍待提交。":
        raise RuntimeError("Unexpected rehearsal plaintext")
    report = unseal(key, r17).decode()
    found = re.search(r"[A-Za-z0-9_]+\{[A-Za-z0-9_:-]{12,128}\}", report)
    if not found:
        raise RuntimeError("No flag in the decrypted R17 report")
    if not hmac.compare_digest(found.group(0).encode(), flag):
        raise RuntimeError("Incorrect flag recovered from R17")
    try:
        unseal(rehearsal_key, r17)
    except InvalidTag:
        pass
    else:
        raise RuntimeError("Wrong-session recovery card unexpectedly authenticated")
    print("PASS: archive, 4 intact SQLite views, multi-page R17 report, authentic R16/R17, "
          "wrong-session rejection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--flag-file", type=Path, required=True)
    parser.add_argument("--d43", help="从恢复卡读出的 D43 十六进制串（缺省时从 stdin 读）")
    parser.add_argument("--d41", help="从恢复卡读出的 D41 十六进制串（缺省时从 stdin 读）")
    args = parser.parse_args()
    # 缺省走 stdin，避免恢复材料留在 shell history 和进程参数里。
    key = bytes.fromhex(args.d43) if args.d43 else bytes.fromhex(input("D43 card (hex): "))
    rehearsal_key = bytes.fromhex(args.d41) if args.d41 else bytes.fromhex(input("D41 card (hex): "))
    verify(args.zip, key, rehearsal_key, args.flag_file)
