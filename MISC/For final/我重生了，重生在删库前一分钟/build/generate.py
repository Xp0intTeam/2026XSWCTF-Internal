"""Create the player evidence ZIP. The case, cache and key are fictional fixtures."""

import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import re
import secrets
import sqlite3
import struct
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent.parent
TILE_SIZE = 64
LOG = """# DeskOps 日志。时间为北京时间（UTC+08:00）。
22:15:30 session=RDP-D41 mode=rehearsal event=card_preview record=OPS-47
22:16:12 event=commit record=OPS-47 revision=R16 session=RDP-D43 note=预检入库
22:16:47 session=RDP-D43 event=desktop_ready operator=nightshift
22:17:09 event=commit record=OPS-47 revision=R17 session=RDP-D43 note=正式交班
22:17:12 session=RDP-D43 event=recovery_card_shown record=OPS-47
22:18:02 event=commit record=OPS-47 revision=R18 session=RDP-D43 note=回滚任务已覆盖现行行
22:18:15 session=RDP-D43 event=disconnect reason=client_closed
22:18:17 event=collect sources=sqlite,desktop_cache snapshot=QZ-04
"""
HANDOVER = """QZ-04 现场采集交接便签

班次：夜班 → 白班     交班人：nightshift     时间：2026-03-11 22:18（UTC+08:00）
对象：ops-47（单机，值班记录主机）

采集范围
  · desk.db 及其同名旁文件，同一时点成对复制，未做合并或清理
  · 桌面会话缓存目录 Cache/，原样带出，未转换

现场情况
  · 22:18 定时回滚脚本已执行，现行值班记录被覆盖，未复核
  · 22:15 有一次演练会话，其画面缓存与正式会话混在同一目录
  · 封存记录只留密文，明文源按流程丢弃

待办
  · 核对 22:17 的正式交班记录
  · 恢复卡随会话缓存一并带出，按会话分套

注意
  · 原包只读，分析请用副本，勿在原包上直接打开或覆盖
  · 恢复卡含封存材料，勿外传
"""

POOLS = ("core-a", "core-b", "core-c")


def duty_report(flag: str) -> str:
    """R17 的明文：一份真实体量的值班记录，flag 写在记录末尾的校验行。

    故意写到 4 KB 以上：sealed_record 的十六进制串会跨出 4096 字节页，只有
    按提交边界把 WAL 视图完整重建出来，才能取到完整记录；直接从旁文件里
    截取十六进制片段是解不开的。
    """
    lines = [
        "值班记录 OPS-47 / R17",
        "类型：正式交班（只允许一次覆盖，禁止回滚）",
        "值班人：nightshift    远程会话：RDP-D43    开始：2026-03-11 22:00（UTC+08:00）",
        "巡检范围：core-pool 48 节点 / 4 扇区 / 2 条审计链路 / 1 份季度归档",
        "-" * 78,
    ]
    for step, (pool, index) in enumerate(
        (item for pool in POOLS for item in ((pool, i) for i in range(1, 17)))
    ):
        clock = 22 * 3600 + step * 21
        hour, rest = divmod(clock, 3600)
        minute, second = divmod(rest, 60)
        lines.append(
            f"{hour:02d}:{minute:02d}:{second:02d}  {pool}-{index:02d}  "
            f"心跳正常  负载 {(index % 5) + 1}.{(index * 3) % 9}  "
            f"磁盘 {60 + index % 20}%  审计链 {(index % 3) + 1} 就绪"
        )
    lines += [
        "-" * 78,
        "交接结论：季度审计归档已封存，明文源按流程丢弃，交接单据归档完毕。",
        f"封存校验：{flag}",
        "备注：本行一旦被覆盖即视为回滚事故，按 QZ-04 流程处置，勿重填。",
    ]
    return "\n".join(lines) + "\n"


def seal(key: bytes, message: str) -> str:
    nonce = secrets.token_bytes(12)
    sealed = AESGCM(key).encrypt(nonce, message.encode(), None)
    return ".".join(part.hex() for part in (nonce, sealed[:-16], sealed[-16:]))


def build_database(path: Path, key: bytes, flag: str) -> tuple[bytes, bytes]:
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE desk_record (
            record_id TEXT PRIMARY KEY, revision TEXT NOT NULL, session_id TEXT NOT NULL,
            status TEXT NOT NULL, sealed_record TEXT
        )""")
        db.executemany("INSERT INTO desk_record VALUES (?, ?, ?, ?, ?)", (
            ("OPS-47", "R00", "", "待提交", None),
            ("OPS-12", "R04", "D35", "旧工单已归档", None),
            ("OPS-61", "R08", "D33", "值班交接已关闭", None),
        ))
        db.commit()
        mode, = db.execute("PRAGMA journal_mode=WAL").fetchone()
        if mode != "wal":
            raise RuntimeError("SQLite did not enter WAL mode")
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

        revisions = (
            ("R16", "已提交 · 预检", seal(key, "预检完成。正式记录仍待提交。")),
            ("R17", "已提交 · 正式交班", seal(key, duty_report(flag))),
            ("R18", "回滚任务覆盖 · 请重新填写", None),
        )
        # 记录必须跨页：否则整串密文会完整落在 WAL 的同一页里，直接被 carve 出来，
        # "按提交边界重建历史视图"这一步就成了摆设。
        if len(revisions[1][2]) <= 4200:
            raise RuntimeError("R17 sealed record must overflow a 4096-byte page")
        for revision, status, sealed in revisions:
            db.execute("""UPDATE desk_record SET revision=?, session_id='D43',
                          status=?, sealed_record=? WHERE record_id='OPS-47'""",
                       (revision, status, sealed))
            db.commit()

        # Read both files while the only connection is still open and no writer runs.
        return path.read_bytes(), path.with_name(path.name + "-wal").read_bytes()


def fonts(font_path: Path | None) -> tuple:
    candidates = [font_path] if font_path else [
        Path("C:/Windows/Fonts/consolab.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        Path("/System/Library/Fonts/Menlo.ttc"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return tuple(ImageFont.truetype(str(candidate), size) for size in (10, 19, 8))
    return tuple(ImageFont.load_default(size=size) for size in (10, 18, 8))


def card(session: str, number: int, chunk: str, faces: tuple, accent: str) -> Image.Image:
    heading, body, footer = faces
    tile = Image.new("RGB", (TILE_SIZE, TILE_SIZE), "#101820")
    draw = ImageDraw.Draw(tile)
    draw.rectangle((0, 0, 63, 63), outline=accent)
    draw.line((0, 15, 63, 15), fill=accent)
    draw.text((4, 2), f"{session} {number}/4", font=heading, fill="#f8f8f8")
    draw.text((7, 26), chunk[:4], anchor="lm", font=body, fill="#ffffff")
    draw.text((7, 44), chunk[4:], anchor="lm", font=body, fill="#ffffff")
    draw.text((4, 53), "OPS-47 / CARD", font=footer, fill="#d0e1ee")
    return tile


def background(label: str, font, accent: str) -> Image.Image:
    tile = Image.new("RGB", (TILE_SIZE, TILE_SIZE), "#15232e")
    draw = ImageDraw.Draw(tile)
    draw.rectangle((2, 3, 61, 60), outline="#607486")
    draw.rectangle((3, 4, 60, 17), fill=accent)
    draw.text((5, 5), "DeskOps", font=font, fill="#101820")
    draw.text((5, 23), label, font=font, fill="#d6e3ec")
    for y in (38, 43, 48):
        draw.line((5, y, 56, y), fill="#536675")
    return tile


def pack_bmc(tiles: list[Image.Image]) -> bytes:
    frames = []
    for tile in tiles:
        bitmap = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRX")
        tile_key = hashlib.blake2s(bitmap, digest_size=8).digest()
        header = tile_key + struct.pack("<HHII", TILE_SIZE, TILE_SIZE, len(bitmap), 0)
        frames.append(header + bitmap)
    return b"".join(frames)


def build_caches(key: bytes, faces: tuple) -> tuple[bytes, bytes]:
    actual_hex = key.hex().upper()
    trial_key = secrets.token_bytes(16)
    while trial_key == key:
        trial_key = secrets.token_bytes(16)
    trial_hex = trial_key.hex().upper()
    colors = ("#93d7e9", "#e3ba76")

    def make_cards(session: str, key_hex: str, accent: str) -> list[Image.Image]:
        return [card(session, index + 1, key_hex[index * 8:(index + 1) * 8], faces, accent)
                for index in range(4)]

    actual = make_cards("D43", actual_hex, colors[0])
    trial = make_cards("D41", trial_hex, colors[1])
    background_tiles = [background(label, faces[0], colors[index % 2]) for index, label in enumerate(
        ("REC LOG", "22:16", "READY", "SYNC", "PENDING", "22:18")
    )]
    first = [actual[3], actual[1], trial[0], trial[2], *background_tiles[:3]]
    second = [actual[0], actual[2], trial[3], trial[1], *background_tiles[3:]]
    rng = secrets.SystemRandom()
    rng.shuffle(first)
    rng.shuffle(second)
    return pack_bmc(first), pack_bmc(second), trial_key


def make_package(output: Path, flag_file: Path, font_path: Path | None) -> None:
    flag = flag_file.read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]+\{[A-Za-z0-9_:-]{12,128}\}", flag):
        raise ValueError("Use a platform flag with a sufficiently long ASCII payload")
    key = secrets.token_bytes(16)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".ops47-") as directory:
        tmp = Path(directory)
        database, wal = build_database(tmp / "desk.db", key, flag)
        first, second, rehearsal_key = build_caches(key, fonts(font_path))
        # 仅供出题人现场核对/验收，不写进选手附件。
        print(f"[generate] D43 recovery card: {key.hex().upper()}", flush=True)
        print(f"[generate] D41 recovery card: {rehearsal_key.hex().upper()}", flush=True)
        staged = tmp / "ops-47.zip"
        with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("ops.log", LOG.encode())
            archive.writestr("handover.txt", HANDOVER.encode())
            archive.writestr("desk.db", database)
            archive.writestr("desk.db-wal", wal)
            archive.writestr("Cache/bcache24.bmc", first)
            archive.writestr("Cache/bcache25.bmc", second)
        staged.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flag-file", type=Path, default=ROOT / "build" / "platform-flag.txt")
    parser.add_argument("--output", type=Path, default=ROOT / "player" / "ops-47.zip")
    parser.add_argument("--font", type=Path)
    args = parser.parse_args()
    make_package(args.output, args.flag_file, args.font)
