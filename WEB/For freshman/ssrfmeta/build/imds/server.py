"""Mock IMDS：只实现本题需要的那几条元数据路径。

真实云主机的 169.254.169.254 由平台提供，这里用容器内的一个服务模拟，
选手从外部无法直接访问，只能通过 web 应用的 SSRF 打到。
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "80"))
AK = os.environ.get("AK", "AKIDctf7f3a9c1e4b2d")
SK = os.environ.get("SK", "Skctf9d1b6a0c4e8f2a7d3b5c")
TOKEN = os.environ.get("SESSION_TOKEN", "IQoJb3JpZ2luX2VjEJr//////////wEaCXVzLWVhc3QtMQ==")
ROLE = os.environ.get("ROLE_NAME", "ctf-role")
INSTANCE_ID = os.environ.get("INSTANCE_ID", "i-0ctf7a3e91d2")


def credentials():
    return {
        "Code": "Success",
        "LastUpdated": "2026-11-06T00:00:00Z",
        "Type": "AWS-HMAC",
        "AccessKeyId": AK,
        "SecretAccessKey": SK,
        "Token": TOKEN,
        "Expiration": "2030-01-01T00:00:00Z",
        # 自定义属性：提示同实例上的 STS / OSS 代理路径
        "ServiceEndpoints": {
            "sts": "/sts",
            "oss": "/oss",
        },
    }


ROUTES = {
    "/latest/meta-data/": "iam/\n",
    "/latest/meta-data/instance-id": INSTANCE_ID + "\n",
    "/latest/meta-data/iam/": "security-credentials/\n",
    "/latest/meta-data/iam/security-credentials/": ROLE + "\n",
    "/latest/meta-data/iam/security-credentials/" + ROLE: None,  # 动态生成
    "/latest/user-data": "#!/bin/sh\n# cloud-init bootstrap\nexport APP_ENV=prod\n",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "EC2Metadata/1.0"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/latest/meta-data/iam/security-credentials/" + ROLE,
                    "/latest/meta-data/iam/security-credentials"):
            body = json.dumps(credentials(), indent=2).encode()
        elif path == "/latest/meta-data/iam/security-credentials/":
            body = (ROLE + "\n").encode()
        elif path in ROUTES and ROUTES[path] is not None:
            body = ROUTES[path].encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[imds] " + fmt % args, flush=True)


if __name__ == "__main__":
    print(f"[imds] listening on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
