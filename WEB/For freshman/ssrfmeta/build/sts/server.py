"""Mock STS：用元数据里泄露的 AK/SK 换一张短期票据。

票据是无状态 HMAC 结构（payload.signature），OSS 用同一个 TICKET_SECRET 校验，
这样两个容器不需要共享存储。
"""
import base64
import hashlib
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8081"))
AK = os.environ.get("AK", "AKIDctf7f3a9c1e4b2d")
SK = os.environ.get("SK", "Skctf9d1b6a0c4e8f2a7d3b5c")
SECRET = os.environ.get("TICKET_SECRET", "ctf-ticket-secret-please-change")
TTL = int(os.environ.get("TICKET_TTL", "300"))


def b64e(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def issue_ticket(scope, ttl):
    payload = json.dumps({"scope": scope, "exp": int(time.time()) + ttl},
                         separators=(",", ":")).encode()
    body = b64e(payload)
    sig = b64e(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return body + "." + sig


class Handler(BaseHTTPRequestHandler):
    server_version = "STS/1.0"

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/":
            body = (b"<h1>STS</h1><p>POST /assume-role with "
                    b"{\"accessKeyId\":\"...\",\"secretAccessKey\":\"...\"}</p>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._json(404, {"error": "NotFound"})

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/assume-role":
            self._json(404, {"error": "NotFound"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self._json(400, {"error": "MalformedBody"})
            return

        ak = str(data.get("accessKeyId", ""))
        sk = str(data.get("secretAccessKey", ""))
        if not (hmac.compare_digest(ak, AK) and hmac.compare_digest(sk, SK)):
            self._json(403, {"error": "InvalidAccessKeyId"})
            return

        exp = int(time.time()) + TTL
        self._json(200, {"ticket": issue_ticket("flag", TTL), "expiresAt": exp})

    def log_message(self, fmt, *args):
        print("[sts] " + fmt % args, flush=True)


if __name__ == "__main__":
    print(f"[sts] listening on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
