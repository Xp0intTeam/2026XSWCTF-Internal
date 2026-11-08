"""Mock OSS：公开的导入文件 + 受票据保护的 /flag。

LinkShot 抓取外链后会把内容上传到这里，返回 /files/<key> 的公开地址；
flag 则放在私有对象里，必须拿 STS 票据才能读。
"""
import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8082"))
FLAG = os.environ["FLAG"]
SECRET = os.environ.get("TICKET_SECRET", "ctf-ticket-secret-please-change")
SERVICE_TOKEN = os.environ.get("SERVICE_TOKEN", "")
MAX_UPLOAD = 2 * 1024 * 1024

FILES = {}


def b64d(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def verify_ticket(ticket):
    try:
        body, sig = ticket.split(".", 1)
        expect = base64.urlsafe_b64encode(
            hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
        ).decode().rstrip("=")
        if not hmac.compare_digest(sig, expect):
            return None
        payload = json.loads(b64d(body))
        if int(payload.get("exp", 0)) < time.time():
            return None
        return payload
    except Exception:
        return None


class Handler(BaseHTTPRequestHandler):
    server_version = "OSS/1.0"

    def _send(self, code, content_type, body):
        raw = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/upload":
            self._send(404, "text/plain", "NotFound")
            return

        token = self.headers.get("X-Service-Token", "")
        if not SERVICE_TOKEN or not hmac.compare_digest(token, SERVICE_TOKEN):
            self._send(403, "application/json", '{"error":"AccessDenied"}')
            return

        name = (urllib.parse.parse_qs(parsed.query).get("name") or [""])[0]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
            self._send(400, "application/json", '{"error":"InvalidKey"}')
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_UPLOAD:
            self._send(413, "application/json", '{"error":"InvalidSize"}')
            return

        data = self.rfile.read(length)
        FILES[name] = data
        self._send(200, "application/json",
                   json.dumps({"key": name, "size": len(data)}))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/":
            items = "".join(
                f"<li>files/{name} ({len(data)} bytes)</li>"
                for name, data in sorted(FILES.items())
            )
            self._send(200, "text/html; charset=utf-8",
                       "<h1>ctf-assets</h1><p>Objects:</p><ul>"
                       "<li>flag (private)</li>"
                       + items + "</ul>")
            return

        if path.startswith("/files/"):
            name = path[len("/files/"):]
            data = FILES.get(name)
            if data is None:
                self._send(404, "text/plain", "NoSuchKey")
                return
            self._send(200, "text/plain; charset=utf-8", data)
            return

        if path == "/flag":
            query = urllib.parse.parse_qs(parsed.query)
            ticket = (self.headers.get("X-Ticket")
                      or self.headers.get("X-Sts-Token")
                      or (query.get("ticket") or [""])[0])
            payload = verify_ticket(ticket) if ticket else None
            if not payload or payload.get("scope") != "flag":
                self._send(403, "application/json",
                           '{"error":"AccessDenied","reason":"valid ticket required"}')
                return
            self._send(200, "text/plain", FLAG + "\n")
            return

        self._send(404, "text/plain", "NoSuchKey")

    def log_message(self, fmt, *args):
        print("[oss] " + fmt % args, flush=True)


if __name__ == "__main__":
    print(f"[oss] listening on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
