#!/usr/bin/env python3
"""Reference solver for Everything Is Wrong.

1. Download the compressed coredump over TLS without a client certificate.
2. Derive the author-side seed (a player must recover it from the JIT code).
3. Carve the masked PKCS#12 keystore out of the core.
4. Authenticate with the recovered certificate and ask for the flag.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import hmac
import lzma
import re
import socket
import ssl
import subprocess
import sys
from pathlib import Path

FLAG_RE = re.compile(rb"(?:FLAG|XSWCTF)\{[^}]*\}")

# Author-side copy of the client's seed.  A player must recover this (and the
# derivation) from the class metadata/JIT code in the core.
KEY_SEED = [
    0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
    0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A,
]
KEY_SALT = bytes([
    0x8C, 0x41, 0xF2, 0x19, 0x6B, 0xD4, 0x03, 0x77,
    0x2E, 0xA9, 0x55, 0xCE, 0x10, 0x93, 0x64, 0x08,
])


def derive_material(domain: int) -> bytes:
    material = bytearray()
    for value in KEY_SEED:
        material.append((value ^ 0x5A) & 0xFF)
        material.append((value >> 8) & 0xFF)
    material.extend(KEY_SALT)
    base = hashlib.sha256(material).digest()
    return hashlib.sha256(base + bytes([domain])).digest()


def derive_tagged(domain: int, tag: int) -> bytes:
    return hashlib.sha256(derive_material(domain) + bytes([tag])).digest()


def derive_secrets() -> tuple[str, bytes, bytes]:
    password = base64.urlsafe_b64encode(derive_tagged(1, 0x50)).decode().rstrip("=")[:24]
    return password, derive_tagged(2, 0x4A), derive_tagged(3, 0x4B)


FLAG_SECRET = derive_tagged(4, 0x46)


def log(message: str) -> None:
    print(f"[solve] {message}", flush=True)


def tls_context(cert_pem: Path | None = None) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    if cert_pem is not None:
        context.load_cert_chain(str(cert_pem))
    return context


def recv_until(sock, marker: bytes) -> bytes:
    data = b""
    while marker not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def recv_line(sock) -> bytes:
    data = b""
    while not data.endswith(b"\n"):
        chunk = sock.recv(1)
        if not chunk:
            break
        data += chunk
    return data


def download_core(host: str, port: int, destination: Path) -> bytes:
    log(f"connecting to {host}:{port} without a client certificate")
    with socket.create_connection((host, port), timeout=30) as raw:
        with tls_context().wrap_socket(raw, server_hostname=host) as tls:
            tls.settimeout(300)
            banner = recv_until(tls, b"<<END>>\n")
            if not banner:
                raise RuntimeError("recovery console did not answer")
            print(banner.decode("utf-8", "replace"), end="")
            tls.sendall(b"NOTES\n")
            note = recv_until(tls, b"<<END>>\n")
            print(note.decode("utf-8", "replace"), end="")
            tls.sendall(b"RECOVER everything-is-wrong\n")
            line = recv_line(tls)
            if not line.startswith(b"SEND "):
                raise RuntimeError(f"recovery console rejected the phrase: {line!r}")
            size = int(line.split()[1])
            chunks = []
            remaining = size
            while remaining:
                try:
                    chunk = tls.recv(min(1 << 20, remaining))
                except ssl.SSLEOFError:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
    payload = b"".join(chunks)
    if len(payload) != size:
        raise RuntimeError(f"short recovery image ({len(payload)} of {size} bytes)")
    destination.write_bytes(payload)
    log(f"saved {destination} ({len(payload)} bytes)")
    if payload.startswith(b"\xfd7zXZ\x00"):
        return lzma.decompress(payload)
    if payload.startswith(b"\x1f\x8b"):
        return gzip.decompress(payload)
    raise RuntimeError(f"server did not return xz/gzip data ({len(payload)} bytes)")


def unmask_at(core: bytes, position: int, length: int, mask: bytes) -> bytes:
    return bytes(core[position + i] ^ mask[i % len(mask)] for i in range(length))


def carve_keystore(core: bytes, password: str, mask: bytes, work: Path) -> Path:
    log("scanning core for the masked PKCS#12")
    needle = bytes([0x30 ^ mask[0], 0x82 ^ mask[1]])
    candidate = work / "candidate.p12"
    hits = 0
    position = 0
    while True:
        position = core.find(needle, position)
        if position < 0:
            break
        hits += 1
        if position + 22 <= len(core):
            prefix = unmask_at(core, position, 22, mask)
            if (prefix[:2] == b"\x30\x82"
                    and prefix[4:7] == b"\x02\x01\x03"
                    and prefix[7:9] == b"\x30\x82"
                    and prefix[11:22] == b"\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x07\x01"):
                length = 4 + (prefix[2] << 8 | prefix[3])
                if 256 <= length <= 1_000_000 and position + length <= len(core):
                    blob = unmask_at(core, position, length, mask)
                    candidate.write_bytes(blob)
                    result = subprocess.run(
                        ["openssl", "pkcs12", "-in", str(candidate),
                         "-passin", f"pass:{password}", "-noout"],
                        capture_output=True,
                    )
                    if result.returncode == 0:
                        final = work / "client.p12"
                        candidate.replace(final)
                        log(f"carved client.p12 ({len(blob)} bytes, {hits} mask hits)")
                        return final
        position += 1
    raise RuntimeError(f"keystore not found (mask hits: {hits})")


def extract_pem(p12: Path, password: str, work: Path) -> Path:
    pem = work / "client.pem"
    subprocess.run(
        ["openssl", "pkcs12", "-in", str(p12), "-passin", f"pass:{password}",
         "-nodes", "-out", str(pem)],
        check=True,
        capture_output=True,
    )
    log(f"extracted client certificate and key to {pem}")
    return pem


def request_flag(host: str, port: int, pem: Path) -> bytes:
    log("authenticating with the recovered client certificate")
    with socket.create_connection((host, port), timeout=30) as raw:
        with tls_context(pem).wrap_socket(raw, server_hostname=host) as tls:
            tls.settimeout(30)
            buffer = b""
            while b"<<END>>" not in buffer:
                chunk = tls.recv(4096)
                if not chunk:
                    raise RuntimeError("server closed before the menu")
                buffer += chunk
            session_match = re.search(rb"session\s*[:=]\s*([0-9a-fA-F]+)", buffer)
            if not session_match:
                raise RuntimeError("session nonce not found in the menu")
            session_token = session_match.group(1).decode("ascii")
            proof = hmac.new(FLAG_SECRET, session_token.encode("utf-8"),
                             hashlib.sha256).hexdigest()
            tls.sendall(f"FLAG {proof}\n".encode("ascii"))
            buffer = b""
            while b"<<END>>" not in buffer:
                chunk = tls.recv(4096)
                if not chunk:
                    break
                buffer += chunk
    print(buffer.decode("utf-8", "replace"), end="")
    match = FLAG_RE.search(buffer)
    if not match:
        raise RuntimeError("no flag in the server response")
    return match.group(0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--work", default="solve_work")
    parser.add_argument(
        "--core",
        help="use an already-decompressed core instead of downloading one",
    )
    args = parser.parse_args()

    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)

    if args.core:
        core = Path(args.core).read_bytes()
        log(f"using local core {args.core} ({len(core)} bytes)")
    else:
        core = download_core(args.host, args.port, work / "core.xz")
        log(f"decompressed core ({len(core)} bytes)")

    password, _jar_mask, p12_mask = derive_secrets()
    log(f"derived password ({len(password)} chars) and masks from the author seed")
    p12 = carve_keystore(core, password, p12_mask, work)
    pem = extract_pem(p12, password, work)
    flag = request_flag(args.host, args.port, pem)
    log(f"flag: {flag.decode()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[solve] error: {exc}", file=sys.stderr)
        sys.exit(1)
