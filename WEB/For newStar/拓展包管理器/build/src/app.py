import os
import json
import site
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from flask import Flask, jsonify, make_response, redirect, request, send_from_directory, session
from jinja2.sandbox import SandboxedEnvironment
from jinja2 import StrictUndefined
from werkzeug.utils import secure_filename

import captcha

APP_DIR = Path(__file__).resolve().parent
PKG_PATH = Path(os.environ.get("PKG_PATH", APP_DIR / "packages")).resolve()
FLAG_PATH = Path(os.environ.get("FLAG_PATH", "/flag.txt")).resolve()
JWT_SECRET = os.environ.get("JWT_SECRET") or f"collab-secret-{uuid.uuid4().hex}"
JWT_ALG = "HS256"
MAX_UPLOAD_SIZE = 8 * 1024

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = JWT_SECRET
app.config.update(
    APP_NAME="协作平台 / 扩展包中心",
    ENVIRONMENT="production",
    PKG_PATH=str(PKG_PATH),
    JWT_SECRET=JWT_SECRET,
    JWT_ALG=JWT_ALG,
    MAX_UPLOAD_SIZE=MAX_UPLOAD_SIZE,
    SUPPORT_EMAIL="ops@collab.local",
)
PKG_PATH.mkdir(parents=True, exist_ok=True)

sandbox = SandboxedEnvironment(autoescape=True, undefined=StrictUndefined)


def issue_token(role="user"):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": f"ops-{role}",
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=2)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def decode_bearer():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None, "missing bearer token"
    token = auth.removeprefix("Bearer ").strip()
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG]), None
    except jwt.PyJWTError as exc:
        return None, str(exc)


def require_admin():
    payload, err = decode_bearer()
    if err:
        return None, (jsonify({"ok": False, "error": err}), 401)
    if payload.get("role") != "admin":
        return None, (jsonify({"ok": False, "error": "admin only"}), 403)
    return payload, None


def list_packages():
    items = []
    for p in sorted(PKG_PATH.iterdir()):
        if p.is_file() and not p.name.startswith("."):
            items.append({
                "name": p.name,
                "size": p.stat().st_size,
                "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
    return items


# ---------- 主页: 上传界面(扩展包中心) ----------

@app.get("/")
def index():
    token = request.cookies.get("token") or issue_token("user")
    html = (APP_DIR / "templates" / "console.html").read_text(encoding="utf-8")
    page = html.replace("{{TOKEN}}", token)
    resp = make_response(page)
    resp.set_cookie("token", token, httponly=False, samesite="Lax")
    return resp


# ---------- 验证码接口(滑块:留言板 / 图片:上传) ----------

@app.get("/api/captcha/slide/generate")
def captcha_slide_generate():
    try:
        return jsonify(ok=True, **captcha.new_slide())
    except Exception as exc:  # noqa: BLE001
        return jsonify(ok=False, error=f"captcha generate failed: {exc}"), 500


@app.post("/api/captcha/slide/verify")
def captcha_slide_verify():
    key = request.form.get("key", "")
    point = request.form.get("point", "")
    try:
        x_str, y_str = point.split(",")
        x, y = int(x_str), int(y_str)
    except ValueError:
        return jsonify(ok=False, error="invalid point"), 400
    token = captcha.verify_slide(key, x, y)
    if token is None:
        return jsonify(ok=False, error="验证失败,请重试"), 400
    return jsonify(ok=True, token=token)


@app.get("/api/captcha/image/generate")
def captcha_image_generate():
    try:
        return jsonify(ok=True, **captcha.new_image())
    except Exception as exc:  # noqa: BLE001
        return jsonify(ok=False, error=f"captcha generate failed: {exc}"), 500


# ---------- 留言板(隐藏路径, 靠目录扫描发现) ----------

@app.get("/board")
def board():
    token = request.cookies.get("token") or issue_token("user")
    my_messages = session.get("messages", [])

    rows = []
    for m in my_messages[-20:]:
        try:
            body = sandbox.from_string(m["content"]).render(config=app.config)
        except Exception as exc:
            body = f"template error: {exc}"
        initial = (m["nick"] or "?")[:1].upper()
        rows.append(
            f'<div class="bubble"><div class="avatar">{initial}</div>'
            f'<div class="bubble-main"><div class="bubble-head"><b>{m["nick"]}</b>'
            f'<span>{m["time"]}</span></div><div class="bubble-body"><p>{body}</p></div></div></div>'
        )

    html = (APP_DIR / "templates" / "index.html").read_text(encoding="utf-8")
    page = html.replace("{{TOKEN}}", token).replace("{{MESSAGES}}", "\n".join(rows) or '<div class="empty">还没有留言，来发一条吧。</div>')
    resp = make_response(page)
    resp.set_cookie("token", token, httponly=False, samesite="Lax")
    return resp


@app.post("/message")
def post_message():
    if not captcha.consume_token(request.form.get("token", "")):
        return jsonify(ok=False, error="请先完成滑块验证,每次留言都需要重新验证"), 403

    nick = (request.form.get("nick") or "匿名").strip()[:20]
    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(ok=False, error="留言内容不能为空"), 400

    messages = session.get("messages", [])
    messages.append({
        "nick": nick,
        "content": content,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    session["messages"] = messages
    return jsonify(ok=True)


@app.get("/api/me")
def api_me():
    token = request.cookies.get("token") or issue_token("user")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        payload = {"role": "guest"}
    return jsonify({"ok": True, "token": token, "claims": payload})


@app.get("/packages")
def packages():
    return jsonify({"ok": True, "pkg_path": str(PKG_PATH), "packages": list_packages()})


@app.post("/packages/upload")
def upload_package():
    if not captcha.verify_image(request.form.get("captcha_id", ""), request.form.get("captcha_text", "")):
        return jsonify(ok=False, error="验证码错误或已过期,请刷新后重试"), 400

    _, failure = require_admin()
    if failure:
        return failure

    if "file" not in request.files:
        return jsonify({"ok": False, "error": "missing file field"}), 400
    f = request.files["file"]
    filename = secure_filename(f.filename or "")
    if not filename:
        return jsonify({"ok": False, "error": "empty filename"}), 400

    data = f.read(MAX_UPLOAD_SIZE + 1)
    if len(data) > MAX_UPLOAD_SIZE:
        return jsonify({"ok": False, "error": "file too large"}), 413

    dest = (PKG_PATH / filename).resolve()
    if not str(dest).startswith(str(PKG_PATH)):
        return jsonify({"ok": False, "error": "invalid path"}), 400
    dest.write_bytes(data)
    return jsonify({"ok": True, "status": "installed", "file": filename, "size": len(data)})


@app.post("/packages/reload")
def reload_packages():
    _, failure = require_admin()
    if failure:
        return failure
    before = set(os.listdir(PKG_PATH))
    site.addsitedir(str(PKG_PATH))
    after = set(os.listdir(PKG_PATH))
    return jsonify({
        "ok": True,
        "status": "reloaded",
        "new_files": sorted(after - before),
        "installed": list_packages(),
    })


@app.get("/packages/file/<path:name>")
def read_package_file(name):
    safe = secure_filename(name)
    if safe != name:
        return jsonify({"ok": False, "error": "invalid filename"}), 400
    target = PKG_PATH / safe
    if not target.exists() or not target.is_file():
        return jsonify({"ok": False, "error": "not found"}), 404
    return send_from_directory(PKG_PATH, safe, mimetype="text/plain")


@app.get("/health")
def health():
    return jsonify({"ok": True, "time": datetime.now().isoformat(timespec="seconds")})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)
