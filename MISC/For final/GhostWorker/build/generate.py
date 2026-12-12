#!/usr/bin/env python3
"""GhostWorker 生成脚本。

必须在 `ghostworker-builder:latest` 镜像内运行（需要 /opt/kernel、/opt/symbols、
musl-gcc、busybox、cpio、qemu-system-x86_64 以及 python3 + cryptography）：

    docker run --rm -v "$PWD/..":/work -w /work ghostworker-builder:latest \
        python3 build/generate.py

流程：
 1. 编译 worker.c / launcher.c（musl 静态）；
 2. 用随机 session_id/seed/mask 派生出 AES-256-GCM 密钥，只把密文与
    “派生素材”放进 initramfs —— 明文 Flag 永远不会进入虚拟机；
 3. 组装最小 BusyBox initramfs（/init 脚本 + 两个把密文 unlink 掉但保留 fd
    的常驻进程：目标进程 + 演练对照进程）；
 4. 串口等到 READY_FOR_DUMP 后再等 2 秒，经 QEMU Monitor 执行
    dump-guest-memory 采集整机物理内存；
 5. 把 memory.raw + symbols/<kernel>.json.xz + incident.txt 压进
    player/ghost-worker.zip（ZIP_DEFLATED level 9）。
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BUILD_DIR = Path(__file__).resolve().parent
ROOT_DIR = BUILD_DIR.parent
PLAYER_DIR = ROOT_DIR / "player"
STAGE_DIR = BUILD_DIR / "_stage"

KERNEL_IMAGE = Path("/opt/kernel/vmlinuz")
KERNEL_VERSION_FILE = Path("/opt/kernel/version")
SYMBOL_DIR = Path("/opt/symbols")
BUSYBOX_PATH = Path("/bin/busybox")
ZIP_NAME = "ghost-worker.zip"

# ---------------------------------------------------------------- 格式常量
ENC_MAGIC = b"GWAUDIT1"
ENC_VERSION = 1
SESSION_LEN = 16
DIGEST_LEN = 32
NONCE_LEN = 12
# magic[8] | version u32 | flags u32 | ct_len u32 | reserved u32 |
# session_id[16] | nonce[12]
ENC_HEADER = struct.Struct("<8sIIII16s12s")
ENC_HEADER_LEN = ENC_HEADER.size  # 52

# ---------------------------------------------------------------- 客户机内布局
# 客户机里不出现 target / practice / audit 这类角色字样：init 脚本、
# 文件名、memfd 名一律中性化，角色只能从二进制与内存内容里分析出来。
ENGINE_BASENAME = "gw-engine-1f.bin"
ENGINE_GUEST_PATH = "/tmp/" + ENGINE_BASENAME
TARGET_CFG_NAME = "v-a.cfg"
TARGET_ENC_NAME = "a-a.enc"
PRACTICE_CFG_NAME = "v-b.cfg"
PRACTICE_ENC_NAME = "a-b.enc"
TARGET_CFG_GUEST = "/tmp/" + TARGET_CFG_NAME
TARGET_ENC_GUEST = "/tmp/" + TARGET_ENC_NAME
PRACTICE_CFG_GUEST = "/tmp/" + PRACTICE_CFG_NAME
PRACTICE_ENC_GUEST = "/tmp/" + PRACTICE_ENC_NAME
TARGET_ROLE = "a"
PRACTICE_ROLE = "b"

READY_TOKEN = "READY_FOR_DUMP"
MONITOR_SOCK = Path("/tmp/gw-monitor.sock")

PRACTICE_PLAINTEXT = (
    b"REHEARSAL-NOTE: this is the drill archive, no production flag was sealed "
    b"here. Keep the exercise running.\n"
)

APPLETS = [
    "sh", "mount", "umount", "mkdir", "mv", "cp", "rm", "chmod", "chown",
    "cat", "echo", "ls", "sleep", "sync", "uname", "ps", "dmesg", "date",
    "hostname", "grep", "cut", "head", "tail", "printf", "ln", "id", "tty",
    "stat", "find", "sed", "sort", "wc", "true", "false", "poweroff",
]

INCIDENT_REPORT = """\
================ GHOSTWORKER / INCIDENT GW-2026-0311 ================

Host      : audit-relay-04 (final-stage audit relay, single socket)
Capture   : full physical memory taken while the box was still warm
Companion : symbols/  -- ISF symbol table for the exact kernel that was booted

 02:14  The quarterly vault rotation ran. It sealed the audit archive,
        handed the sealed blob to the resident worker and dropped the
        plaintext source before the job returned.
 02:19  The resident worker was not in the process table any more.
        No process named "worker" or "audit" existed.
        The rotation log insists the job "completed and cleaned up".
 02:26  One operator kept insisting the process was still alive: it
        answered to a signal, it hung off init, and it wore a kernel
        thread name. Nobody believed him.
 02:31  Memory captured, host powered down, no further log entries.

Notes from the handover
  * The sealed archive was never written to any journal we can read.
  * Whatever the worker touched still smells like an open handle.
  * Symbol table for the booted kernel ships next to the image.
  * Answer the question: what was sealed, and who still holds it?

=====================================================================
"""


def log(message: str) -> None:
    print(f"[generate] {message}", flush=True)


def run(cmd, **kwargs):
    printable = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd)
    log(f"exec: {printable}")
    return subprocess.run(cmd, check=True, **kwargs)


# ---------------------------------------------------------------- 加密与素材
def read_flag() -> bytes:
    flag_file = BUILD_DIR / "platform-flag.txt"
    text = flag_file.read_bytes().strip()
    if not text:
        raise SystemExit(f"{flag_file} 为空")
    return text


def new_session_id() -> bytes:
    raw = "GW-" + secrets.token_hex(6) + "0"
    return raw[:SESSION_LEN].encode("ascii")


def derive_key(seed: bytes, mask: bytes, session_id: bytes) -> bytes:
    """SHA256( (seed XOR mask) || session_id )，与 worker.c 中 gw_derive_key 一致。"""
    mixed = bytes(a ^ b for a, b in zip(seed, mask))
    return hashlib.sha256(mixed + session_id).digest()


def ctx_seal(session_id: bytes, seed: bytes, mask: bytes) -> bytes:
    """SHA256(session_id || seed || mask) 前 8 字节，与 worker.c 中 gw_ctx_seal 一致。"""
    return hashlib.sha256(session_id + seed + mask).digest()[:8]


def ctx_checksum(session_id: bytes, seed: bytes, mask: bytes) -> int:
    acc = 0x1F0A2B3C
    for byte in session_id + seed + mask:
        acc = ((acc * 131) & 0xFFFFFFFF) ^ byte
    return acc


def build_material() -> dict:
    session_id = new_session_id()
    seed = secrets.token_bytes(DIGEST_LEN)
    mask = secrets.token_bytes(DIGEST_LEN)
    return {
        "session_id": session_id,
        "seed": seed,
        "mask": mask,
        "key": derive_key(seed, mask, session_id),
        "seal": ctx_seal(session_id, seed, mask),
        "checksum": ctx_checksum(session_id, seed, mask),
    }


def build_enc(plaintext: bytes, material: dict) -> bytes:
    nonce = secrets.token_bytes(NONCE_LEN)
    body = AESGCM(material["key"]).encrypt(nonce, plaintext, None)
    header = ENC_HEADER.pack(
        ENC_MAGIC, ENC_VERSION, 0, len(body), 0, material["session_id"], nonce
    )
    return header + body


def build_cfg(material: dict) -> bytes:
    return material["session_id"] + material["seed"] + material["mask"]


# ---------------------------------------------------------------- 编译
def compile_binaries(bindir: Path) -> tuple[Path, Path]:
    compiler = shutil.which("musl-gcc")
    if compiler is None:
        raise SystemExit("容器内缺少 musl-gcc，请确认使用 ghostworker-builder:latest")
    bindir.mkdir(parents=True, exist_ok=True)

    worker_out = bindir / "worker"
    launcher_out = bindir / "launcher"
    flags = ["-static", "-O1", "-fno-inline", "-Wall"]

    run([compiler, *flags, "-o", str(worker_out), str(BUILD_DIR / "worker.c")])
    run([compiler, *flags, "-o", str(launcher_out), str(BUILD_DIR / "launcher.c")])
    for binary in (worker_out, launcher_out):
        os.chmod(binary, 0o755)
        log(f"built {binary.name}: {binary.stat().st_size} bytes")
    return worker_out, launcher_out


# ---------------------------------------------------------------- initramfs
def busybox_applets() -> set[str]:
    out = subprocess.run(
        [str(BUSYBOX_PATH), "--list"], capture_output=True, text=True, check=True
    ).stdout
    return set(out.split())


def write_init_script(tree: Path) -> None:
    script = f"""#!/bin/sh
# GhostWorker guest initramfs init
export PATH=/bin
/bin/mount -t proc proc /proc
/bin/mount -t sysfs sysfs /sys
/bin/mount -t devtmpfs devtmpfs /dev
/bin/mkdir -p /tmp /run
/bin/mount -t tmpfs -o size=96m,mode=1777 tmpfs /tmp
/bin/mv /engine/{ENGINE_BASENAME} \\
        /engine/{TARGET_CFG_NAME} \\
        /engine/{TARGET_ENC_NAME} \\
        /engine/{PRACTICE_CFG_NAME} \\
        /engine/{PRACTICE_ENC_NAME} \\
        /tmp/
/bin/rm -rf /engine
/bin/chmod 0755 {ENGINE_GUEST_PATH}
/bin/launcher {ENGINE_GUEST_PATH} \\
    {TARGET_CFG_GUEST} {TARGET_ENC_GUEST} {TARGET_ROLE} \\
    {PRACTICE_CFG_GUEST} {PRACTICE_ENC_GUEST} {PRACTICE_ROLE}
/bin/sleep 1
echo {READY_TOKEN}
exec /bin/sleep 86400
"""
    init_path = tree / "init"
    init_path.write_text(script, encoding="utf-8")
    os.chmod(init_path, 0o755)


def stage_initramfs(
    tree: Path,
    worker_bin: Path,
    launcher_bin: Path,
    target_blob: bytes,
    target_cfg: bytes,
    practice_blob: bytes,
    practice_cfg: bytes,
) -> None:
    if tree.exists():
        shutil.rmtree(tree)

    (tree / "bin").mkdir(parents=True)
    (tree / "engine").mkdir(parents=True)
    for name in ("dev", "proc", "sys", "tmp", "run"):
        (tree / name).mkdir(parents=True, exist_ok=True)

    shutil.copy2(BUSYBOX_PATH, tree / "bin" / "busybox")
    os.chmod(tree / "bin" / "busybox", 0o755)

    present = busybox_applets()
    for applet in APPLETS:
        if applet in present and not (tree / "bin" / applet).exists():
            os.symlink("busybox", tree / "bin" / applet)

    shutil.copy2(launcher_bin, tree / "bin" / "launcher")
    os.chmod(tree / "bin" / "launcher", 0o755)
    shutil.copy2(worker_bin, tree / "engine" / ENGINE_BASENAME)
    os.chmod(tree / "engine" / ENGINE_BASENAME, 0o755)

    (tree / "engine" / TARGET_CFG_NAME).write_bytes(target_cfg)
    (tree / "engine" / TARGET_ENC_NAME).write_bytes(target_blob)
    (tree / "engine" / PRACTICE_CFG_NAME).write_bytes(practice_cfg)
    (tree / "engine" / PRACTICE_ENC_NAME).write_bytes(practice_blob)

    write_init_script(tree)


def build_initramfs(tree: Path, out_path: Path) -> Path:
    cmd = "find . -mindepth 1 -print0 | cpio --null -o -H newc --owner root:root 2>/dev/null"
    archive = subprocess.run(
        ["/bin/sh", "-c", cmd], cwd=tree, capture_output=True, check=True
    ).stdout
    if not archive:
        raise SystemExit("cpio 打包失败")
    out_path.write_bytes(gzip.compress(archive, 9))
    log(f"initramfs: {out_path.name} ({out_path.stat().st_size} bytes)")
    return out_path


# ---------------------------------------------------------------- QEMU 串口 + Monitor
class SerialLog(threading.Thread):
    """后台读取 QEMU stdio 串口输出。"""

    def __init__(self, stream, log_path: Path):
        super().__init__(daemon=True)
        self.stream = stream
        self.log_path = log_path
        self.lines: list[str] = []
        self.lock = threading.Lock()

    def run(self) -> None:
        with self.log_path.open("w", encoding="utf-8") as sink:
            for raw in iter(self.stream.readline, b""):
                line = raw.decode("utf-8", "replace").rstrip()
                with self.lock:
                    self.lines.append(line)
                sink.write(line + "\n")
                sink.flush()
                log(f"serial: {line}")

    def wait_for(self, token: str, timeout: float) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.lock:
                if any(token in line for line in self.lines):
                    return True
            time.sleep(0.2)
        return False


class HmpConsole:
    """HMP（human monitor）unix socket 客户端，用 human-monitor-command 之外的文本协议。"""

    def __init__(self, path: Path, timeout: float = 60.0):
        deadline = time.time() + timeout
        last_error: Exception | None = None
        self.sock: socket.socket | None = None
        while time.time() < deadline:
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(5.0)
                sock.connect(str(path))
                self.sock = sock
                break
            except OSError as exc:  # socket 还没起来
                last_error = exc
                time.sleep(0.2)
        if self.sock is None:
            raise SystemExit(f"无法连接 QEMU monitor {path}: {last_error}")
        self.buffer = b""

    def _read_until_prompt(self, timeout: float) -> str:
        deadline = time.time() + timeout
        while b"(qemu)" not in self.buffer:
            remain = deadline - time.time()
            if remain <= 0:
                raise TimeoutError("QEMU monitor 响应超时")
            self.sock.settimeout(min(remain, 5.0))
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                continue
            if not chunk:
                raise ConnectionError("QEMU monitor 连接中断")
            self.buffer += chunk
        index = self.buffer.rfind(b"(qemu)")
        consumed = self.buffer[:index]
        self.buffer = self.buffer[index + len(b"(qemu)"):]
        return consumed.decode("utf-8", "replace")

    def swallow_banner(self) -> None:
        try:
            self._read_until_prompt(15.0)
        except (TimeoutError, ConnectionError):
            pass

    def command(self, line: str, timeout: float = 120.0) -> str:
        self.sock.sendall(line.encode() + b"\n")
        return self._read_until_prompt(timeout)


def elf_declared_size(path: Path) -> int:
    """从 ELF 程序头推算 dump 文件应有的字节数。"""
    try:
        with path.open("rb") as handle:
            header = handle.read(64)
            if len(header) < 64 or header[:4] != b"\x7fELF":
                return 0
            phoff = struct.unpack_from("<Q", header, 0x20)[0]
            phentsize = struct.unpack_from("<H", header, 0x36)[0]
            phnum = struct.unpack_from("<H", header, 0x38)[0]
            total = 0
            for index in range(phnum):
                handle.seek(phoff + index * phentsize)
                entry = handle.read(56)
                if len(entry) < 56:
                    break
                if struct.unpack_from("<I", entry, 0x00)[0] != 1:  # PT_LOAD
                    continue
                offset = struct.unpack_from("<Q", entry, 0x08)[0]
                filesz = struct.unpack_from("<Q", entry, 0x20)[0]
                total = max(total, offset + filesz)
            return total
    except OSError:
        return 0


def capture_memory(
    initramfs: Path,
    dump_path: Path,
    memory_mb: int,
    use_kvm: bool,
    boot_timeout: float,
) -> None:
    qemu = shutil.which("qemu-system-x86_64")
    if qemu is None:
        raise SystemExit("容器内缺少 qemu-system-x86_64")

    if dump_path.exists():
        dump_path.unlink()
    if MONITOR_SOCK.exists():
        MONITOR_SOCK.unlink()

    cmd = [qemu]
    if use_kvm:
        cmd += ["-enable-kvm", "-cpu", "host"]
    else:
        cmd += ["-cpu", "max"]
    cmd += [
        "-machine", "pc",
        "-m", f"{memory_mb}M",
        "-smp", "2",
        "-kernel", str(KERNEL_IMAGE),
        "-initrd", str(initramfs),
        "-append", "console=ttyS0 nokaslr rdinit=/init panic=-1 loglevel=7",
        "-nographic",
        "-serial", "stdio",
        "-no-reboot",
        "-monitor", f"unix:{MONITOR_SOCK},server,nowait",
    ]

    log("启动 QEMU（KVM）" if use_kvm else "启动 QEMU（TCG 软件模拟）")
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    serial = SerialLog(proc.stdout, STAGE_DIR / "serial.log")
    serial.start()

    monitor: HmpConsole | None = None
    try:
        if not serial.wait_for(READY_TOKEN, boot_timeout):
            raise SystemExit(f"{boot_timeout:.0f}s 内没有等到 {READY_TOKEN}，见 _stage/serial.log")
        log(f"收到 {READY_TOKEN}，再等 2 秒让页缓存与进程状态稳定")
        time.sleep(2.0)

        monitor = HmpConsole(MONITOR_SOCK)
        monitor.swallow_banner()
        log(f"dump-guest-memory -> {dump_path}")
        reply = monitor.command(f"dump-guest-memory {dump_path}", timeout=900.0)
        if reply.strip():
            log(f"monitor: {reply.strip()}")
    finally:
        if monitor is not None:
            try:
                monitor.command("quit", timeout=30.0)
            except Exception:  # noqa: BLE001 - 退出阶段尽力而为
                pass
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=30)

    if not dump_path.exists():
        raise SystemExit("QEMU 没有生成内存镜像")

    expected = elf_declared_size(dump_path)
    deadline = time.time() + 120
    while time.time() < deadline:
        size = dump_path.stat().st_size
        if expected and size >= expected:
            break
        time.sleep(0.5)
    size = dump_path.stat().st_size
    with dump_path.open("rb") as handle:
        head = handle.read(4)
    if head != b"\x7fELF":
        raise SystemExit(f"{dump_path} 不是 ELF 物理内存转储（头 {head!r}）")
    if expected and size < expected:
        raise SystemExit(f"内存转储不完整：{size} / {expected} 字节")
    log(f"memory dump: {size} bytes（ELF 声明 {expected} bytes）")


# ---------------------------------------------------------------- 符号表与打包
def kernel_version() -> str:
    if not KERNEL_VERSION_FILE.exists():
        raise SystemExit("缺少 /opt/kernel/version")
    return KERNEL_VERSION_FILE.read_text(encoding="utf-8").strip()


def find_symbols(version: str) -> Path:
    candidates = [
        SYMBOL_DIR / f"linux-{version}.json.xz",
        *sorted(SYMBOL_DIR.glob("linux-*.json.xz")),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise SystemExit(f"{SYMBOL_DIR} 下找不到 ISF 符号表")


def package(zip_path: Path, dump_path: Path, symbols: Path, version: str) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(dump_path, "memory.raw")
        archive.write(symbols, f"symbols/linux-{version}.json.xz")
        incident = STAGE_DIR / "incident.txt"
        incident.write_text(INCIDENT_REPORT, encoding="utf-8")
        archive.write(incident, "incident.txt")
    log(f"打包完成：{zip_path}（{zip_path.stat().st_size / 1048576:.1f} MiB）")


def guard_no_plaintext(dump_path: Path, needles: list[tuple[str, bytes]]) -> None:
    data = dump_path.read_bytes()
    for label, needle in needles:
        if needle and needle in data:
            raise SystemExit(f"内存镜像中出现明文 {label}，构建中止")
    log(f"明文泄漏自查通过（{len(needles)} 项）")


def main() -> int:
    parser = argparse.ArgumentParser(description="GhostWorker 生成脚本")
    parser.add_argument("--memory", type=int, default=256, help="客户机内存（MB），默认 256")
    parser.add_argument("--no-kvm", action="store_true", help="强制关闭 KVM 加速")
    parser.add_argument("--boot-timeout", type=float, default=180.0, help="等待串口信号的最长秒数")
    parser.add_argument("--zip", default=str(PLAYER_DIR / ZIP_NAME), help="输出 zip 路径")
    args = parser.parse_args()

    for required in (KERNEL_IMAGE, SYMBOL_DIR, BUSYBOX_PATH):
        if not required.exists():
            raise SystemExit(f"缺少构建依赖：{required}")

    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    flag = read_flag()

    log("编译 worker / launcher")
    worker_bin, launcher_bin = compile_binaries(STAGE_DIR / "bin")

    log("派生目标进程与演练进程的密钥材料（明文 Flag 只在宿主机侧参与加密）")
    target = build_material()
    practice = build_material()
    target_enc = build_enc(flag, target)
    practice_enc = build_enc(PRACTICE_PLAINTEXT, practice)
    log(f"target  : session={target['session_id'].decode()} ct={len(target_enc) - ENC_HEADER_LEN} bytes")
    log(f"practice: session={practice['session_id'].decode()} ct={len(practice_enc) - ENC_HEADER_LEN} bytes")

    log("组装最小 BusyBox initramfs")
    tree = STAGE_DIR / "initramfs"
    stage_initramfs(
        tree,
        worker_bin,
        launcher_bin,
        target_enc,
        build_cfg(target),
        practice_enc,
        build_cfg(practice),
    )
    initramfs = build_initramfs(tree, STAGE_DIR / "initramfs.cpio.gz")

    kvm_dev = Path("/dev/kvm")
    use_kvm = (not args.no_kvm) and kvm_dev.exists() and os.access(kvm_dev, os.R_OK | os.W_OK)
    dump_path = STAGE_DIR / "memory.raw"
    capture_memory(initramfs, dump_path, args.memory, use_kvm, args.boot_timeout)

    guard_no_plaintext(
        dump_path,
        [
            ("flag", flag),
            ("演练提示", PRACTICE_PLAINTEXT.strip()),
            ("target AES 密钥", target["key"]),
            ("practice AES 密钥", practice["key"]),
        ],
    )

    version = kernel_version()
    symbols = find_symbols(version)
    log(f"符号表：{symbols.name}（内核 {version}）")

    package(Path(args.zip), dump_path, symbols, version)
    log("完成。下一步：python3 build/verify.py 做端到端验收")
    return 0


if __name__ == "__main__":
    sys.exit(main())
