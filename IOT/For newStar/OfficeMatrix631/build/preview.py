#!/usr/bin/env python3
"""
OfficeMatrix 631 - operator print preview service.

CTF glue. Result retrieval for the print device, plus the device's factory
reset button. It exposes exactly two operations,

    GET  /preview/<take-up-code>   the rendered output for a take-up code
    POST /reset                    return the device to factory settings

and never returns anything the device did not produce.

Hardening (see PREVIEW_SECURITY_AUDIT.md):

  * the code is validated against an ANCHORED regex on the RAW request line,
    with no percent-decoding and no normalisation whatsoever, so '..', '/',
    '\\', '%2e', null bytes and every other traversal spelling are rejected
    before they can reach the filesystem
  * the filesystem is not otherwise reachable: there is no path parameter, no
    upload, no listing, no shell, no template engine
  * responses are text/plain, bounded, and never reflect the request
  * the result store is mounted read-only and the process runs as an
    unprivileged uid
  * the reset endpoint cannot reset anything by itself: it only drops a nonce
    into a shared control directory that the device's own watcher polls, and the
    nonce is shape-checked on both sides. POST only, so a browser or messaging
    client prefetching this URL cannot wipe a player's work
  * the maintenance token is not present in this container at all
"""
import os
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RESULT_DIR = "/results"
RESET_DIR = "/resetctl"
RESET_WAIT = 25.0
RESET_LOCK = threading.Lock()
TOKEN_RE = re.compile(rb"^[A-Za-z0-9_-]{8,64}$")
MAX_BYTES = 64 * 1024
BIND = ("127.0.0.1", 8080)


class Handler(BaseHTTPRequestHandler):
    server_version = "OfficeMatrix-Preview/1.4"
    sys_version = ""

    # ------------------------------------------------------------------ utils
    def _send(self, code, body: bytes, ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, fmt, *args):   # keep the access log terse and harmless
        sys.stderr.write("preview: %s\n" % (fmt % args))

    # ------------------------------------------------------------------ routes
    def do_GET(self):
        self._handle()

    def do_HEAD(self):
        self._handle()

    def _handle(self):
        raw = self.path.split("?", 1)[0]

        if raw in ("/", "/healthz"):
            self._send(200, b"OfficeMatrix 631 preview service: OK\n")
            return

        if raw == "/reset":
            # Deliberately does not act: a state change must not be reachable
            # with GET, because browsers and messaging clients prefetch links.
            self._send(405, b"POST to /reset to return the device to factory defaults\n")
            return

        prefix = "/preview/"
        if not raw.startswith(prefix):
            self._send(404, b"not found\n")
            return

        token = raw[len(prefix):].encode("utf-8", "surrogateescape")

        # Anchored check on the raw bytes. No decoding, no normalisation.
        if not TOKEN_RE.match(token):
            self._send(400, b"invalid take-up code\n")
            return

        name = token.decode("ascii")
        # Defence in depth: the regex already excludes separators and dots.
        if os.sep in name or (os.altsep and os.altsep in name) or name.startswith("."):
            self._send(400, b"invalid take-up code\n")
            return

        path = os.path.join(RESULT_DIR, name)

        # Confine to the result store even if the checks above were bypassed.
        if os.path.dirname(os.path.realpath(path)) != os.path.realpath(RESULT_DIR):
            self._send(400, b"invalid take-up code\n")
            return

        try:
            with open(path, "rb") as fh:
                body = fh.read(MAX_BYTES)
                truncated = fh.read(1) != b""
        except FileNotFoundError:
            self._send(404, b"no completed job for that take-up code\n")
            return
        except OSError:
            self._send(500, b"result store unavailable\n")
            return

        if truncated:
            body = body[: MAX_BYTES - 32] + b"\n[output truncated by preview service]\n"

        self._send(200, body)

    # The only state-changing verb this service accepts.
    def do_POST(self):
        if self.path.split("?", 1)[0] == "/reset":
            self._reset()
            return
        self._send(405, b"method not allowed\n")

    def _reset(self):
        """Ask the device to return to its factory configuration.

        This service cannot do it itself: it holds no privileges and the result
        store is read-only to it. It drops a nonce into the shared control
        directory the device polls, then waits for that nonce to be echoed back,
        so the caller learns the device is ready instead of guessing.
        """
        with RESET_LOCK:
            nonce = secrets.token_hex(8)
            try:
                tmp = os.path.join(RESET_DIR, ".request.tmp")
                with open(tmp, "w") as fh:
                    fh.write(nonce)
                os.replace(tmp, os.path.join(RESET_DIR, "request"))
            except OSError:
                self._send(503, b"device reset service unavailable\n")
                return

            done = os.path.join(RESET_DIR, "done")
            deadline = time.monotonic() + RESET_WAIT
            while time.monotonic() < deadline:
                try:
                    with open(done) as fh:
                        if fh.read(64).strip() == nonce:
                            self._send(200, b"device reset to factory defaults\n")
                            return
                except OSError:
                    pass
                time.sleep(0.3)

            self._send(504, b"device did not acknowledge the reset in time\n")

    def do_PUT(self):
        self._send(405, b"method not allowed\n")

    def do_DELETE(self):
        self._send(405, b"method not allowed\n")


def main():
    if not os.path.isdir(RESULT_DIR):
        sys.stderr.write("preview: %s missing\n" % RESULT_DIR)
        return 1
    srv = ThreadingHTTPServer(BIND, Handler)
    srv.daemon_threads = True
    sys.stderr.write("preview: listening on %s:%d\n" % BIND)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
