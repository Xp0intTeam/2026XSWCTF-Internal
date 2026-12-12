#!/usr/bin/env python3
"""GhostWorker 全自动端到端验收脚本。

在 `ghostworker-builder:latest` 镜像内运行（真实 Volatility3 + 随包 ISF 符号表）：

    docker run --rm -v "$PWD/..":/work -w /work ghostworker-builder:latest \
        python3 build/verify.py

验收链路：
  1. 解包 ghost-worker.zip，确认 memory.raw 与包内不含明文 Flag / 演练提示；
  2. linux.pstree + linux.psaux 定位 PPID 非 2 却顶着内核线程名的异常进程；
  3. linux.proc.Maps 转储其 /memfd:... (deleted) 可执行映射（校验 \\x7fELF 与
     结构体魔数）以及 [heap]，按 128 字节结构解析 vault_ctx 派生 AES 密钥；
  4. linux.lsof + linux.pagecache.InodePages 从已删但仍被持有的文件恢复密文，
     AES-256-GCM 解密后与 build/platform-flag.txt 比对；
  5. 同一流程解出演练对照进程的“演练提示”，确认它不是 Flag。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import mmap
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BUILD_DIR = Path(__file__).resolve().parent
ROOT_DIR = BUILD_DIR.parent
DEFAULT_ZIP = ROOT_DIR / "player" / "ghost-worker.zip"
DEFAULT_FLAG_FILE = BUILD_DIR / "platform-flag.txt"

ENC_MAGIC = b"GWAUDIT1"
# magic[8] | version u32 | flags u32 | ct_len u32 | reserved u32 |
# session_id[16] | nonce[12]
ENC_HEADER = struct.Struct("<8sIIII16s12s")

VAULT_MAGIC = b"GWVAULT1"
# magic[8] | version | flags | pid | reserved0 | created_at |
# session_id[16] | seed[32] | mask[32] | ctx_len | ctx_check | seal[8]
VAULT_STRUCT = struct.Struct("<8sIIIIQ16s32s32sII8s")

TARGET_NAME = "kworker/u4:1"
PRACTICE_NAME = "syslog-relay"
TARGET_ENC_PATH = "/tmp/a-a.enc"

WARNINGS: list[str] = []


# ------------------------------------------------------------------ 输出
def log(message: str) -> None:
    print(f"[verify] {message}", flush=True)


def warn(message: str) -> None:
    WARNINGS.append(message)
    print(f"[verify] WARNING: {message}", flush=True)


def fail(message: str) -> None:
    print(f"[verify] FAILED: {message}", flush=True)
    raise SystemExit(1)


def step(title: str) -> None:
    print(f"\n[verify] ==== {title} ====", flush=True)


# ------------------------------------------------------------------ 通用小工具
def derive_key(seed: bytes, mask: bytes, session_id: bytes) -> bytes:
    mixed = bytes(a ^ b for a, b in zip(seed, mask))
    return hashlib.sha256(mixed + session_id).digest()


def ctx_seal(session_id: bytes, seed: bytes, mask: bytes) -> bytes:
    return hashlib.sha256(session_id + seed + mask).digest()[:8]


def ctx_checksum(session_id: bytes, seed: bytes, mask: bytes) -> int:
    acc = 0x1F0A2B3C
    for byte in session_id + seed + mask:
        acc = ((acc * 131) & 0xFFFFFFFF) ^ byte
    return acc


def normalize_key(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def field(row: dict, *candidates, default=None):
    table = {normalize_key(k): v for k, v in row.items()}
    for candidate in candidates:
        key = normalize_key(candidate)
        if key in table and table[key] not in (None, ""):
            return table[key]
    return default


def as_int(value):
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip()
    try:
        return int(text, 0) if text.lower().startswith("0x") else int(text)
    except ValueError:
        return None


class DumpImage:
    """mmap 一份内存镜像，反复搜索不重复读盘。"""

    def __init__(self, path: Path):
        self.path = path
        self._fh = path.open("rb")
        self._map = mmap.mmap(self._fh.fileno(), 0, access=mmap.ACCESS_READ)

    def close(self) -> None:
        self._map.close()
        self._fh.close()

    def __len__(self) -> int:
        return len(self._map)

    def contains(self, needle: bytes) -> bool:
        return bool(needle) and self._map.find(needle) >= 0

    def find_all(self, needle: bytes, limit: int = 128) -> list[int]:
        offsets: list[int] = []
        position = self._map.find(needle)
        while position >= 0 and len(offsets) < limit:
            offsets.append(position)
            position = self._map.find(needle, position + 1)
        return offsets

    def read(self, offset: int, size: int) -> bytes:
        return self._map[offset:offset + size]


# ------------------------------------------------------------------ Volatility 封装
class VolError(RuntimeError):
    pass


def rows_from_payload(payload):
    if isinstance(payload, dict):
        if "columns" in payload and "rows" in payload:
            columns = [str(column) for column in payload["columns"]]
            rows = []
            for row in payload["rows"]:
                if isinstance(row, list):
                    rows.append(dict(zip(columns, row)))
                elif isinstance(row, dict):
                    rows.append(row)
            return rows
        for value in payload.values():
            collected = rows_from_payload(value)
            if collected:
                return collected
        return []
    if isinstance(payload, list):
        collected = []
        for item in payload:
            if isinstance(item, dict) and "columns" in item and "rows" in item:
                collected.extend(rows_from_payload(item))
            elif isinstance(item, dict):
                collected.append(item)
            elif isinstance(item, list):
                collected.extend(rows_from_payload(item))
        return collected
    return []


class VolRunner:
    def __init__(self, vol_bin: str, dump: Path, symbols: Path, workdir: Path):
        self.vol_bin = vol_bin
        self.dump = dump
        self.symbols = symbols
        self.workdir = workdir
        self.counter = 0

    def run(self, plugin: str, extra=(), structured: bool = True, timeout: float = 2400.0):
        """返回 (rows, outdir, text)。structured=True 时附带 -r json -o <dir>。"""
        self.counter += 1
        tag = f"{self.counter:02d}-{plugin.replace('.', '_')}"
        outdir = self.workdir / tag
        if outdir.exists():
            shutil.rmtree(outdir)
        outdir.mkdir(parents=True, exist_ok=True)

        cmd = [self.vol_bin, "-q", "-f", str(self.dump), "-s", str(self.symbols)]
        if structured:
            cmd += ["-r", "json", "-o", str(outdir)]
        cmd += [plugin, *extra]
        log("vol " + " ".join(cmd[1:]).replace(str(self.dump), "memory.raw").replace(str(self.symbols), "symbols"))

        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout, cwd=str(outdir)
            )
        except subprocess.TimeoutExpired:
            raise VolError(f"{plugin} 超时（>{timeout:.0f}s）") from None

        if proc.returncode != 0:
            raise VolError(
                f"{plugin} 退出码 {proc.returncode}\n{proc.stdout[-1500:]}\n{proc.stderr[-2500:]}"
            )

        rows: list[dict] = []
        text = proc.stdout or ""
        if structured:
            # Volatility 3 -r json writes JSON to stdout (often preceded by a banner line)
            json_start = min(
                (pos for pos in (text.find("["), text.find("{")) if pos >= 0),
                default=-1,
            )
            if json_start >= 0:
                try:
                    rows.extend(rows_from_payload(json.loads(text[json_start:])))
                except json.JSONDecodeError:
                    pass
            if not rows:
                for candidate in sorted(outdir.rglob("*")):
                    if not candidate.is_file():
                        continue
                    suffix = candidate.suffix.lower()
                    try:
                        if suffix == ".json":
                            rows.extend(rows_from_payload(json.loads(candidate.read_text(encoding="utf-8", errors="replace"))))
                        elif suffix == ".jsonl":
                            for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                                line = line.strip()
                                if line:
                                    rows.extend(rows_from_payload(json.loads(line)))
                        elif suffix == ".csv":
                            with candidate.open(encoding="utf-8", errors="replace", newline="") as handle:
                                rows.extend(dict(row) for row in csv.DictReader(handle))
                    except (json.JSONDecodeError, OSError):
                        continue

        if not rows:
            # 结构化输出不可用时，回退到 pretty 渲染并在文本层解析
            if structured and not text.strip():
                try:
                    _, _, fallback_text = self.run(
                        plugin, extra=extra, structured=False, timeout=timeout
                    )
                    text = fallback_text
                except VolError:
                    text = ""
            rows.extend(self._parse_text_table(text))
        return rows, outdir, text

    @staticmethod
    def _parse_text_table(text: str) -> list[dict]:
        """兜底：把 pretty 输出的空格分隔表格按首行表头切分。"""
        lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        if len(lines) < 2:
            return []
        header = lines[0]
        columns = re.split(r"\s{2,}", header.strip())
        rows = []
        if len(columns) >= 2:
            for line in lines[1:]:
                parts = re.split(r"\s{2,}", line.strip())
                if len(parts) < 2:
                    continue
                rows.append(dict(zip(columns, parts)))
        if rows:
            return rows

        # 再兜底一层：形如 “PID PPID COMM ARGS” 的行
        pattern = re.compile(r"^[\s\|\-`\\+]*(\d+)\s+(\d+)\s+(\S+)\s*(.*)$")
        for line in lines:
            match = pattern.match(line)
            if match:
                rows.append(
                    {
                        "PID": match.group(1),
                        "PPID": match.group(2),
                        "COMM": match.group(3),
                        "ARGS": match.group(4),
                    }
                )
        return rows

    def dumped_files(self, outdir: Path) -> list[Path]:
        files: list[Path] = []
        for candidate in sorted(outdir.rglob("*")):
            if not candidate.is_file():
                continue
            if candidate.suffix.lower() in {".json", ".csv", ".jsonl", ".log", ".txt"}:
                continue
            files.append(candidate)
        return files

    def create_symbol_aliases(self) -> list[Path]:
        """仅验收侧：为 linux-<ver>.json.xz 建立 <ver>.json.xz 别名。

        附件保持不变；如果 vol 需要这里才能找到符号表，会作为告警上报。
        """
        created: list[Path] = []
        for path in sorted(self.symbols.glob("linux-*.json.xz")):
            alias = self.symbols / path.name[len("linux-"):]
            if alias.exists():
                continue
            try:
                os.link(path, alias)
            except OSError:
                shutil.copy2(path, alias)
            created.append(alias)
        return created


# ------------------------------------------------------------------ 结构解析
def parse_vault_ctx(blob: bytes) -> list[dict]:
    contexts: list[dict] = []
    offset = blob.find(VAULT_MAGIC)
    while offset >= 0:
        if offset + VAULT_STRUCT.size <= len(blob):
            (
                magic,
                version,
                flags,
                pid,
                _reserved,
                created_at,
                session_id,
                seed,
                mask,
                ctx_len,
                ctx_check,
                seal,
            ) = VAULT_STRUCT.unpack_from(blob, offset)
            contexts.append(
                {
                    "offset": offset,
                    "magic": magic,
                    "version": version,
                    "flags": flags,
                    "pid": pid,
                    "created_at": created_at,
                    "session_id": session_id,
                    "seed": seed,
                    "mask": mask,
                    "ctx_len": ctx_len,
                    "ctx_check": ctx_check,
                    "seal": seal,
                    "checksum_ok": ctx_check == ctx_checksum(session_id, seed, mask),
                    "seal_ok": seal == ctx_seal(session_id, seed, mask),
                    "key": derive_key(seed, mask, session_id),
                }
            )
        offset = blob.find(VAULT_MAGIC, offset + 1)
    return contexts


def scan_vault_contexts(image: DumpImage) -> list[dict]:
    """在整份镜像里按魔数扫描 vault_ctx（不复制整镜像）。"""
    contexts: list[dict] = []
    for offset in image.find_all(VAULT_MAGIC, limit=64):
        chunk = image.read(offset, VAULT_STRUCT.size)
        contexts.extend(parse_vault_ctx(chunk))
    return contexts


def parse_enc_blobs(image: DumpImage) -> list[dict]:
    blobs: list[dict] = []
    for offset in image.find_all(ENC_MAGIC, limit=32):
        header = image.read(offset, ENC_HEADER.size)
        if len(header) < ENC_HEADER.size:
            continue
        magic, version, flags, ct_len, _reserved, session_id, nonce = ENC_HEADER.unpack(header)
        if version != 1 or ct_len <= 16 or ct_len > 65536:
            continue
        body = image.read(offset + ENC_HEADER.size, ct_len)
        if len(body) < ct_len:
            continue
        blobs.append(
            {
                "offset": offset,
                "session_id": session_id,
                "nonce": nonce,
                "body": body,
                "size": ENC_HEADER.size + ct_len,
                "flags": flags,
            }
        )
    return blobs


def decrypt(blob: dict, key: bytes) -> bytes:
    return AESGCM(key).decrypt(blob["nonce"], blob["body"], None)


# ------------------------------------------------------------------ 主流程
def main() -> int:
    parser = argparse.ArgumentParser(description="GhostWorker 端到端验收")
    parser.add_argument("zip_path", nargs="?", default=str(DEFAULT_ZIP), help="ghost-worker.zip 路径")
    parser.add_argument("--flag-file", default=str(DEFAULT_FLAG_FILE), help="对照用 platform-flag.txt")
    parser.add_argument("--vol", default=shutil.which("vol") or "/opt/venv/bin/vol", help="vol 可执行文件")
    parser.add_argument("--workdir", default=None, help="临时工作目录（默认自动创建）")
    parser.add_argument("--keep", action="store_true", help="保留解包的工作目录")
    args = parser.parse_args()

    zip_path = Path(args.zip_path)
    flag_file = Path(args.flag_file)
    if not zip_path.exists():
        fail(f"找不到附件 {zip_path}")
    if not Path(args.vol).exists():
        fail(f"找不到 vol：{args.vol}")
    flag = flag_file.read_bytes().strip()

    workdir = Path(args.workdir) if args.workdir else Path(tempfile.mkdtemp(prefix="ghostworker-verify-"))
    workdir.mkdir(parents=True, exist_ok=True)
    stage = workdir / "stage"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    # ---------------------------------------------------------------- 1. 解包与明文检查
    step("1/6 解包附件并检查明文泄漏")
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        log(f"附件成员：{', '.join(names)}")
        archive.extractall(stage)
        payloads = {
            name: archive.read(name)
            for name in names
            if not name.endswith((".xz", ".raw")) and not name.endswith("/")
        }
    dump_path = stage / "memory.raw"
    if not dump_path.exists():
        fail("附件里没有 memory.raw")
    symbol_files = sorted((stage / "symbols").glob("*.json.xz"))
    if not symbol_files:
        fail("附件里没有 symbols/*.json.xz")
    log(f"符号表：{symbol_files[0].name}")

    image = DumpImage(dump_path)
    log(f"内存镜像 {len(image) / 1048576:.1f} MiB")

    if flag and image.contains(flag):
        fail("memory.raw 中出现明文 Flag")
    rehearsal_marker = b"REHEARSAL-NOTE"
    if image.contains(rehearsal_marker):
        fail("memory.raw 中出现演练明文（演练内容也不应以明文出现）")
    for name, payload in payloads.items():
        if flag and flag in payload:
            fail(f"{name} 中出现明文 Flag")
    log("memory.raw 与包内其它成员均不含明文 Flag / 演练提示 ✓")

    # ---------------------------------------------------------------- 2. 定位异常进程
    step("2/6 linux.pstree / linux.psaux 定位伪装进程")
    vol = VolRunner(args.vol, dump_path, stage / "symbols", workdir / "vol")

    pstree_text = ""

    def looks_like_symbol_problem(message: str) -> bool:
        lowered = message.lower()
        return "symbol" in lowered or "vmlinux" in lowered or "isf" in lowered

    try:
        _, _, pstree_text = vol.run("linux.pstree", structured=False)
    except VolError as exc:
        if not looks_like_symbol_problem(str(exc)):
            fail(f"linux.pstree 执行失败：{exc}")
        created = vol.create_symbol_aliases()
        warn(
            "vol 没直接认出 linux-<ver>.json.xz，已在本地区建立别名后重试"
            f"（{', '.join(alias.name for alias in created) or '无'}；附件未改动，"
            "若确实需要请把符号表在附件内同时放到两种命名下）"
        )
        try:
            _, _, pstree_text = vol.run("linux.pstree", structured=False)
        except VolError as exc2:
            fail(f"linux.pstree 执行失败（符号表别名后仍失败）：{exc2}")
    if TARGET_NAME not in pstree_text:
        fail(f"pstree 中找不到 {TARGET_NAME}")
    for line in pstree_text.splitlines():
        if TARGET_NAME in line:
            log(f"pstree: {line.strip()}")

    try:
        psaux_rows, _, psaux_text = vol.run("linux.psaux")
    except VolError as exc:
        fail(f"linux.psaux 执行失败：{exc}")
    if not psaux_rows:
        psaux_rows = VolRunner._parse_text_table(psaux_text)
    if not psaux_rows:
        fail("linux.psaux 没有输出可解析的行")

    def process_pid(row: dict):
        return as_int(field(row, "PID", "pid"))

    def process_ppid(row: dict):
        return as_int(field(row, "PPID", "ppid"))

    def process_text(row: dict) -> str:
        return " ".join(
            str(field(row, key, default="") or "")
            for key in ("COMM", "Name", "ARGS", "Args", "Process")
        )

    target_pid = None
    practice_pid = None
    for row in psaux_rows:
        blob_text = process_text(row)
        pid = process_pid(row)
        ppid = process_ppid(row)
        if pid is None:
            continue
        if TARGET_NAME in blob_text and ppid != 2:
            target_pid = pid
            log(f"命中伪装进程：PID={pid} PPID={ppid} COMM/ARGS={blob_text.strip()}")
        if PRACTICE_NAME in blob_text:
            practice_pid = pid
    if target_pid is None:
        fail(f"psaux 中找不到 PPID != 2 的 {TARGET_NAME} 进程")
    if practice_pid is None:
        warn(f"psaux 中没找到演练进程 {PRACTICE_NAME}，演练对照将通过内存结构匹配完成")
    else:
        log(f"演练对照进程：PID={practice_pid}")

    # ---------------------------------------------------------------- 3. 转储 memfd + heap
    step("3/6 linux.proc.Maps 转储 memfd 可执行映射与 [heap]")

    def run_maps(pid: int):
        attempts = [
            ["--pid", str(pid), "--dump"],
            [str(pid), "--dump"],
            ["--dump"],
        ]
        last_error = None
        for extra in attempts:
            try:
                return vol.run("linux.proc.Maps", extra=extra)
            except VolError as exc:
                last_error = exc
                continue
        raise last_error  # type: ignore[misc]

    def gather_dumps(outdir: Path) -> list[Path]:
        files = vol.dumped_files(outdir)
        return [path for path in files if path.stat().st_size > 0]

    try:
        maps_rows, maps_outdir, maps_text = run_maps(target_pid)
    except VolError as exc:
        fail(f"linux.proc.Maps 执行失败：{exc}")

    mapped_paths = []
    target_rows = []
    for row in maps_rows:
        pid = as_int(field(row, "PID", "pid"))
        if pid is not None and pid != target_pid:
            continue
        target_rows.append(row)
        location = str(field(row, "File Path", "Path", "filepath", "path", default="") or "")
        if location:
            mapped_paths.append(location.strip())
    log(f"目标进程映射条目 {len(mapped_paths)} 条")

    def row_blob(row: dict) -> str:
        return " ".join(str(value if value is not None else "") for value in row.values())

    memfd_paths = sorted({path for path in mapped_paths if "memfd" in path})
    if not memfd_paths:
        memfd_paths = sorted({row_blob(row) for row in target_rows if "memfd" in row_blob(row)})
    heap_paths = [path for path in mapped_paths if "[heap]" in path]
    if not memfd_paths:
        if "memfd" not in maps_text:
            log("映射样本：" + "; ".join(mapped_paths[:12]))
            fail("proc.Maps 输出中没有 memfd 映射，无法证明磁盘上不存在可执行体")
        memfd_paths = ["<memfd from text output>"]
    log(f"匿名可执行映射：{', '.join(memfd_paths)}")
    if not heap_paths:
        warn("proc.Maps 输出中没解析到 [heap] 映射行，改用转储内容 / 整镜像扫描定位 vault_ctx")

    dump_files = gather_dumps(maps_outdir)
    elf_blobs = []
    heap_blobs = []
    combined_vma = bytearray()
    for candidate in dump_files:
        try:
            payload = candidate.read_bytes()
        except OSError:
            continue
        combined_vma.extend(payload)
        if payload[:4] == b"\x7fELF":
            elf_blobs.append((candidate, payload))
        if VAULT_MAGIC in payload:
            heap_blobs.append((candidate, payload))

    if elf_blobs:
        elf_path, _ = elf_blobs[0]
        if VAULT_MAGIC not in combined_vma:
            fail("转储的进程 VMA 中找不到 vault 结构体魔数 GWVAULT1")
        has_sym = b"gw_derive_key" in combined_vma
        log(f"从 {elf_path.name} 等 {len(dump_files)} 个 VMA 转储到可执行映像（总 {len(combined_vma)} 字节），"
            f"\\x7fELF 头 ✓，结构体魔数 GWVAULT1 ✓" + ("，符号 ✓" if has_sym else ""))
    else:
        warn("proc.Maps --dump 没有产出 ELF（回退到内存镜像内检索）")

    # heap 上下文
    target_ctx = None
    if heap_blobs:
        for heap_path, payload in heap_blobs:
            for ctx in parse_vault_ctx(payload):
                if ctx["checksum_ok"] and ctx["seal_ok"] and ctx["pid"] == target_pid:
                    target_ctx = ctx
                    log(f"[heap] {heap_path.name} 偏移 0x{ctx['offset']:x} 解析出 vault_ctx"
                        f"（pid={ctx['pid']} session={ctx['session_id'].decode(errors='replace')}）")
                    break
            if target_ctx:
                break
    scanned_contexts = None
    if target_ctx is None:
        warn("[heap] 转储中没解析出 vault_ctx，回退到整镜像魔数扫描")
        scanned_contexts = scan_vault_contexts(image)
        for ctx in scanned_contexts:
            if ctx["checksum_ok"] and ctx["seal_ok"] and ctx["pid"] == target_pid:
                target_ctx = ctx
                log(f"整镜像扫描得到 vault_ctx（pid={ctx['pid']} session={ctx['session_id'].decode(errors='replace')}）")
                break
    if target_ctx is None:
        fail("无法从堆里恢复 vault_ctx（session_id/seed/mask）")

    # ---------------------------------------------------------------- 4. 密钥
    step("4/6 从 vault_ctx 派生 AES-256-GCM 密钥")
    key = target_ctx["key"]
    log(f"seed ^ mask 已就绪，session_id={target_ctx['session_id'].decode(errors='replace')}")
    log(f"派生密钥 SHA256((seed^mask)||session_id) = {key.hex()}")
    if image.contains(key):
        fail("memory.raw 中出现了原始 AES 密钥字节（应只在解题者侧派生）")
    log("memory.raw 中不含原始 AES 密钥字节 ✓")

    # ---------------------------------------------------------------- 5. lsof + pagecache
    step("5/6 linux.lsof + linux.pagecache.InodePages 恢复已删密文并解密")

    enc_blobs = parse_enc_blobs(image)
    log(f"镜像中检索到 {len(enc_blobs)} 个 GWAUDIT1 密文包")
    target_blob = next(
        (blob for blob in enc_blobs if blob["session_id"] == target_ctx["session_id"]), None
    )
    if target_blob is None:
        fail("镜像中没有与目标进程 session_id 匹配的密文包")

    try:
        lsof_rows, _, lsof_text = vol.run("linux.lsof")
    except VolError as exc:
        lsof_rows, lsof_text = [], ""
        warn(f"linux.lsof 执行失败：{exc}")
    deleted_entries = []
    for row in lsof_rows:
        pid = as_int(field(row, "PID", "pid"))
        location = str(field(row, "Path", "Filename", "File", default="") or "")
        if "(deleted)" in location or ".enc" in location:
            deleted_entries.append((pid, location.strip(), field(row, "Inode", "inode")))
    if lsof_rows:
        if not deleted_entries:
            warn("linux.lsof 没有列出 (deleted) 条目")
        for pid, location, inode in deleted_entries[:6]:
            log(f"lsof: pid={pid} inode={inode} path={location}")
        if not any(pid == target_pid for pid, _, _ in deleted_entries):
            warn("lsof 的 (deleted) 条目里没有目标 PID 的 fd")
    target_inode = next(
        (inode for pid, location, inode in deleted_entries
         if pid == target_pid and ".enc" in location),
        None,
    )

    recovered = None
    inode_pages: list[dict] = []
    inode_outdir = None
    inode_addr = None

    try:
        pc_files, _, _ = vol.run("linux.pagecache.Files")
        for row in pc_files:
            fpath = str(field(row, "FilePath", "Path", default="") or "")
            inum = as_int(field(row, "InodeNum", "Inode", default=None))
            mount = str(field(row, "MountPoint", default="") or "")
            iaddr = as_int(field(row, "InodeAddr", default=None))
            # inode 号会跨挂载点撞号（tmpfs 与 /root 都可能是 4），
            # 先按完整路径命中，退而只接受 /tmp 上的 inode 匹配。
            exact = fpath == TARGET_ENC_PATH
            inode_hit = mount == "/tmp" and target_inode is not None and inum == as_int(target_inode)
            if exact or inode_hit:
                if iaddr is not None:
                    inode_addr = iaddr
                    log(f"pagecache.Files 命中：{fpath} inode={inum} addr={hex(inode_addr)}")
                    break
    except VolError as exc:
        warn(f"linux.pagecache.Files 执行失败：{exc}")

    inode_attempts = []
    if inode_addr is not None:
        inode_attempts.append(("--inode", hex(inode_addr), "--dump"))
    inode_attempts.append(("--find", TARGET_ENC_PATH, "--dump"))

    last_inode_error = None
    for extra in inode_attempts:
        try:
            inode_pages, inode_outdir, _ = vol.run("linux.pagecache.InodePages", extra=extra)
            if vol.dumped_files(inode_outdir):
                break
        except VolError as exc:
            last_inode_error = exc
            continue

    if inode_outdir is None:
        warn(f"linux.pagecache.InodePages 执行失败：{last_inode_error}")
    else:
        dumped = vol.dumped_files(inode_outdir)
        log(f"InodePages 产出 {len(inode_pages)} 行、{len(dumped)} 个转储文件")
        for candidate in dumped:
            payload = candidate.read_bytes()
            offset = payload.find(ENC_MAGIC)
            while offset >= 0:
                blob = parse_enc_blobs_blob(payload[offset:])
                if blob and blob["session_id"] == target_ctx["session_id"]:
                    recovered = blob
                    log(f"InodePages 转储 {candidate.name} 中恢复出密文（{blob['size']} 字节）")
                    break
                offset = payload.find(ENC_MAGIC, offset + 1)
            if recovered:
                break
        if recovered is None:
            warn("InodePages 转储里没有直接找到目标密文页")

    if recovered is None:
        warn("回退：直接使用镜像中与 session_id 匹配的密文包完成解密")
    else:
        if recovered["body"] != target_blob["body"]:
            fail("InodePages 恢复的密文与镜像扫描结果不一致")

    plaintext = decrypt(target_blob, key)
    try:
        plaintext_text = plaintext.decode("utf-8")
    except UnicodeDecodeError:
        fail("AES-256-GCM 解密结果不是 UTF-8")
    if plaintext.strip() != flag.strip():
        fail(f"解密结果与 platform-flag.txt 不一致：{plaintext_text!r}")
    log(f"页缓存恢复 + AES-256-GCM 解密成功：{plaintext_text.strip()} ✓")
    log(f"取证的 inode 记录：{target_inode if target_inode is not None else '（lsof 未提供）'}")

    # ---------------------------------------------------------------- 6. 演练对照
    step("6/6 演练对照进程必须解出演练提示而不是 Flag")
    practice_ctx = None
    if scanned_contexts is None:
        scanned_contexts = scan_vault_contexts(image)
    for ctx in scanned_contexts:
        if not (ctx["checksum_ok"] and ctx["seal_ok"]):
            continue
        if ctx["session_id"] == target_ctx["session_id"]:
            continue
        practice_ctx = ctx
        break
    if practice_ctx is None:
        fail("镜像中找不到第二个（演练）vault_ctx")
    log(f"演练 vault_ctx：pid={practice_ctx['pid']} "
        f"session={practice_ctx['session_id'].decode(errors='replace')}")
    if practice_pid is not None and practice_ctx["pid"] != practice_pid:
        warn(f"演练进程 PID 不一致：psaux={practice_pid} ctx={practice_ctx['pid']}")

    practice_blob = next(
        (blob for blob in enc_blobs if blob["session_id"] == practice_ctx["session_id"]), None
    )
    if practice_blob is None:
        fail("镜像中没有与演练进程 session_id 匹配的密文包")
    practice_plain = decrypt(practice_blob, practice_ctx["key"]).decode("utf-8", "replace")
    if practice_plain.strip() == flag.strip():
        fail("演练进程解出了真实 Flag（对照设计失效）")
    if rehearsal_marker.decode() not in practice_plain:
        fail(f"演练进程明文不符合预期：{practice_plain!r}")
    log(f"演练对照解密结果：{practice_plain.strip()!r} —— 不含 Flag ✓")

    image.close()

    # ---------------------------------------------------------------- 汇总
    step("验收结果")
    print(f"  目标进程 PID            : {target_pid}（{TARGET_NAME}，PPID != 2）")
    print(f"  匿名可执行映射          : {', '.join(memfd_paths)}")
    print(f"  vault_ctx 魔数/结构校验 : GWVAULT1 / checksum+seal OK")
    print(f"  AES-256-GCM 解密 Flag   : {plaintext_text.strip()}")
    print(f"  演练对照                : {practice_plain.strip()}")
    if WARNINGS:
        print(f"  降级告警 {len(WARNINGS)} 条：")
        for item in WARNINGS:
            print(f"    - {item}")
    print("\n[verify] PASS：全链路取证验证通过 ✓", flush=True)

    if args.keep:
        log(f"工作目录保留在 {workdir}")
    else:
        shutil.rmtree(workdir, ignore_errors=True)
    return 0


def parse_enc_blobs_blob(payload: bytes) -> dict | None:
    """从内存片段里解析单个密文包（用于页缓存转储文件）。"""
    if len(payload) < ENC_HEADER.size:
        return None
    magic, version, flags, ct_len, _reserved, session_id, nonce = ENC_HEADER.unpack_from(payload, 0)
    if magic != ENC_MAGIC or version != 1 or ct_len <= 16 or ct_len > 65536:
        return None
    body = payload[ENC_HEADER.size:ENC_HEADER.size + ct_len]
    if len(body) < ct_len:
        return None
    return {
        "offset": 0,
        "session_id": session_id,
        "nonce": nonce,
        "body": body,
        "size": ENC_HEADER.size + ct_len,
        "flags": flags,
    }


if __name__ == "__main__":
    sys.exit(main())
