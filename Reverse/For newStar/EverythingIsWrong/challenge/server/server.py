#!/usr/bin/env python3
"""Everything-Is-Wrong vault server.

One TLS port.  Clients that present a CA-signed certificate get the vault
protocol.  Clients that present no certificate land on a crash-recovery
console; the incident phrase releases the compressed coredump.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import secrets
import socket
import ssl
import sys
import threading
import time

EXPECTED_CLIENT_CN = "alice"
CORE_WAIT_SECONDS = 300
CORE_SEND_TIMEOUT = 3600
MAX_LINE = 4096
CORE_RATE_SECONDS = 60
FLAG_RATE_SECONDS = 1
PLACEHOLDER_FLAGS = (
    "FLAG{test_flag}",
    "XSWCTF{!!!!_FLAG_ERROR_ASK_ADMIN_!!!!}",
)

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


FLAG_SECRET = derive_tagged(4, 0x46)

RECOVERY_BANNER = [
    "=" * 62,
    "  EVERYTHING-IS-WRONG // CRASH RECOVERY CONSOLE",
    "=" * 62,
    "One operator crash image is quarantined.",
    "A preauth recovery note is available (NOTES).",
    "Commands: HELP | NOTES | RECOVER <phrase> | QUIT",
    "-" * 62,
]

RECOVERY_NOTE = [
    "=" * 62,
    "  RECOVERY NOTE // OPERATOR CRASH",
    "=" * 62,
    "The quarantine release phrase is the incident codename.",
    "The codename is the console header, lowercased, with spaces",
    "replaced by hyphens.",
    "-" * 62,
]

ENTRIES = {
    1: ("notice.txt", [
        "AUDIT NOTICE 2026-11-06",
        "The operator client crashed while the vault was unlocked.",
        "Its core image is exposed to unauthenticated TLS clients on this",
        "same port.  This is a temporary recovery measure.  Do not share it.",
    ]),
    2: ("manifesto.txt", [
        "The vault exists because we kept losing things.",
        "Keys, manifests, postmortems, the occasional flag.",
        "Everything is stored twice and trusted once.",
        "If you can read this, the certificate worked.",
    ]),
    3: ("todo.txt", [
        "[ ] rotate the operator certificate",
        "[x] enable client certificate authentication",
        "[ ] stop dumping client memory into a world-readable file",
        "[ ] ask alice why the menu looks like that",
    ]),
    4: ("secrets.txt", [
        "This entry is intentionally empty.",
        "The flag is not stored in the vault entries; ask for it directly.",
    ]),
}


def log(*parts: object) -> None:
    stamp = time.strftime("%H:%M:%S")
    print(f"[{stamp}]", *parts, flush=True)


def normalize_phrase(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def common_name(cert: dict) -> str:
    for rdn in cert.get("subject", ()):
        for key, value in rdn:
            if key == "commonName":
                return value
    return "?"


class VaultServer:
    def __init__(self, runtime: str, bind: str, port: int, staging: bool = False) -> None:
        self.runtime = runtime
        self.bind = bind
        self.port = port
        self.staging = staging
        self.core_path = os.path.join(runtime, "core.xz")
        self.started = time.time()
        self.flag = os.environ.get("FLAG", "FLAG{test_flag}")
        if self.flag in PLACEHOLDER_FLAGS:
            log("warning: FLAG is not set, using the placeholder flag")
        self.rate_lock = threading.Lock()
        self.core_last = 0.0
        self.flag_last = 0.0

    def rate_ok(self, attr: str, interval: float) -> tuple[bool, float]:
        """Global rate check: return (allowed, seconds_to_wait)."""
        now = time.time()
        with self.rate_lock:
            last = getattr(self, attr)
            if now - last < interval:
                return False, interval - (now - last)
            setattr(self, attr, now)
            return True, 0.0

    # -- TLS ---------------------------------------------------------------

    def build_context(self) -> ssl.SSLContext:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(
            os.path.join(self.runtime, "server-chain.crt"),
            os.path.join(self.runtime, "server.key"),
        )
        context.load_verify_locations(os.path.join(self.runtime, "ca.crt"))
        context.verify_mode = ssl.CERT_OPTIONAL
        return context

    def run(self) -> None:
        context = self.build_context()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self.bind, self.port))
        listener.listen(64)
        log(f"listening on {self.bind}:{self.port}")

        while True:
            raw, address = listener.accept()
            thread = threading.Thread(
                target=self.handle, args=(context, raw, address), daemon=True
            )
            thread.start()

    def handle(self, context: ssl.SSLContext, raw: socket.socket, address) -> None:
        conn = None
        try:
            raw.settimeout(30)
            conn = context.wrap_socket(raw, server_side=True)
            cert = conn.getpeercert()
            if not cert:
                self.serve_recovery(conn, address)
            else:
                self.serve_vault(conn, address, cert)
        except (ssl.SSLError, OSError, ValueError) as exc:
            log(f"connection from {address} failed: {exc}")
        finally:
            try:
                if conn is not None:
                    conn.close()
                else:
                    raw.close()
            except OSError:
                pass

    # -- unauthenticated: recovery console --------------------------------

    def serve_recovery(self, conn: ssl.SSLSocket, address) -> None:
        log(f"recovery console from {address}")
        conn.settimeout(120)
        self.send_frame(conn, RECOVERY_BANNER)
        buffer = b""
        attempts = 0
        while True:
            data = conn.recv(MAX_LINE)
            if not data:
                return
            buffer += data
            if len(buffer) > MAX_LINE * 4:
                self.send_frame(conn, ["ERROR: request too large"])
                return
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                text = raw_line.decode("utf-8", "replace").strip()
                if not text:
                    continue
                command, _, argument = text.partition(" ")
                verb = command.upper()
                if verb == "HELP":
                    self.send_frame(conn, RECOVERY_BANNER)
                elif verb in {"NOTES", "NOTE"}:
                    self.send_frame(conn, RECOVERY_NOTE)
                elif verb == "QUIT":
                    return
                elif verb == "RECOVER":
                    if normalize_phrase(argument) == "everythingiswrong":
                        allowed, wait = self.rate_ok("core_last", CORE_RATE_SECONDS)
                        if not allowed:
                            log(f"recovery rate-limited for {address[0]} ({wait:.0f}s)")
                            self.send_frame(conn, [
                                f"RATE LIMIT: recovery image already served; retry in {int(wait) + 1}s"
                            ])
                            return
                        log(f"recovery phrase accepted from {address}")
                        self.stream_core(conn, address)
                        return
                    attempts += 1
                    log(f"recovery phrase denied from {address} ({attempts})")
                    self.send_frame(conn, [f"DENIED {attempts}/5"])
                    if attempts >= 5:
                        return
                else:
                    self.send_frame(conn, ["ERROR: unknown command, try HELP"])

    def stream_core(self, conn: ssl.SSLSocket, address) -> None:
        size = 0
        deadline = time.time() + CORE_WAIT_SECONDS
        while time.time() < deadline:
            try:
                size = os.path.getsize(self.core_path)
                if size > 0:
                    break
            except OSError:
                size = 0
            time.sleep(0.2)
        else:
            log(f"recovery from {address} timed out waiting for the dump")
            return

        conn.sendall(f"SEND {size}\n".encode("ascii"))
        conn.settimeout(CORE_SEND_TIMEOUT)
        sent = 0
        with open(self.core_path, "rb") as core:
            while True:
                chunk = core.read(1 << 20)
                if not chunk:
                    break
                conn.sendall(chunk)
                sent += len(chunk)
        log(f"recovery image sent to {address}: {sent} bytes")

    # -- authenticated: vault protocol ------------------------------------

    def serve_vault(self, conn: ssl.SSLSocket, address, cert: dict) -> None:
        conn.settimeout(None)
        cn = common_name(cert)
        session = secrets.token_hex(8)
        log(f"authenticated client {address} CN={cn} session={session}")

        self.send_frame(conn, self.menu(conn, cn, session))

        buffer = b""
        while True:
            data = conn.recv(MAX_LINE)
            if not data:
                break
            buffer += data
            if len(buffer) > MAX_LINE * 4:
                self.send_frame(conn, ["ERROR: request too large"])
                break
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                line = raw_line.decode("utf-8", "replace").strip()
                if not line:
                    continue
                lines, close = self.command(line, conn, cn, session)
                if lines is not None:
                    self.send_frame(conn, lines)
                if close:
                    return

    def command(self, line: str, conn: ssl.SSLSocket, cn: str, session: str):
        parts = line.split()
        verb = parts[0].upper()

        if verb == "HELP":
            return self.menu(conn, cn, session), False
        if verb == "PING":
            return ["PONG"], False
        if verb == "INFO":
            return [
                "server=everything-is-wrong-vault",
                "version=1.0",
                f"tls={conn.version()}",
                f"cipher={conn.cipher()[0]}",
                f"client=CN={cn}",
                f"session={session}",
                f"uptime={int(time.time() - self.started)}s",
                f"entries={len(ENTRIES)}",
            ], False
        if verb == "LIST":
            return [
                f"{number:>2}  {name:<14} {lines[0]}"
                for number, (name, lines) in ENTRIES.items()
            ], False
        if verb == "READ":
            if len(parts) != 2 or not parts[1].isdigit():
                return ["ERROR: usage: READ <entry>"], False
            entry = ENTRIES.get(int(parts[1]))
            if entry is None:
                return ["ERROR: no such entry"], False
            return entry[1], False
        if verb == "FLAG":
            allowed, wait = self.rate_ok("flag_last", FLAG_RATE_SECONDS)
            if not allowed:
                peer = conn.getpeername()[0]
                log(f"flag rate-limited for {peer} ({wait:.2f}s)")
                return [f"ERROR: rate limited; retry in {wait:.1f}s"], False
            if self.staging:
                log(f"staging flag request logged for CN={cn} session={session}")
                return [
                    "STAGING: flag request logged.",
                    "An operator has been notified to put the flag here.",
                ], False
            if cn != EXPECTED_CLIENT_CN:
                log(f"flag denied for CN={cn}")
                return [f"ERROR: flag is only issued to {EXPECTED_CLIENT_CN}"], False
            if len(parts) != 2:
                return ["ERROR: FLAG <proof> required; proof = HMAC-SHA256(client_secret, session)"], False
            expected = hmac.new(FLAG_SECRET, session.encode("utf-8"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(parts[1].strip().lower(), expected):
                log(f"flag proof rejected for CN={cn} session={session}")
                return ["ERROR: invalid proof"], False
            log(f"flag issued to CN={cn} session={session}")
            return [self.flag], False
        if verb == "QUIT":
            return ["bye"], True
        return ["ERROR: unknown command, try HELP"], False

    def send_frame(self, conn: ssl.SSLSocket, lines: list[str]) -> None:
        payload = "\n".join(lines) + "\n<<END>>\n"
        conn.sendall(payload.encode("utf-8"))

    def menu(self, conn: ssl.SSLSocket, cn: str, session: str) -> list[str]:
        return [
            "=" * 62,
            "  THE EVERYTHING-IS-WRONG VAULT  ::  mTLS required",
            "=" * 62,
            f"connection : {conn.version()} / {conn.cipher()[0]}",
            f"identity   : CN={cn}",
            f"session    : {session}",
            "-" * 62,
            "commands",
            "  HELP       show this menu",
            "  INFO       connection and server metadata",
            "  PING       liveness check",
            "  LIST       list vault entries",
            "  READ <n>   read vault entry n",
            "  FLAG <proof>  retrieve the flag; proof = HMAC-SHA256(client_secret, session)",
            "  QUIT       disconnect",
            "-" * 62,
        ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", default="/var/lib/vault")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--staging", action="store_true",
                        help="refuse FLAG requests (setup vault)")
    args = parser.parse_args()

    server = VaultServer(args.runtime, args.bind, args.port, args.staging)
    try:
        server.run()
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
