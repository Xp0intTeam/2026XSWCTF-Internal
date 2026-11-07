import base64
import os
import socket
import sqlite3
import subprocess
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

import jwt
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from flask import Flask, g, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import NotFound
from werkzeug.security import check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "portal.db"
STATIC_DIR = BASE_DIR / "static"
LOG_DIR = Path("/var/log/portal")

AES_KEY = b"P0rtal@2025Key!!"
AES_IV = b"2025@PortalIV16!"

JWT_SECRET = os.environ.get("JWT_SECRET", "portal-local-dev-secret")
JWT_ALGORITHM = "HS256"
TOKEN_HOURS = 8

START_TIME = time.time()

LOGON_STANDARD = "STANDARD_PASSWORD_LOGON"
LOGON_TEST_NIL = "TEST_NIL_PASSWORD_LOGON"

ANNOUNCEMENTS = [
    {
        "id": 1,
        "title": "关于 2026 年国庆节放假安排的通知",
        "category": "行政",
        "date": "2026-09-28",
        "content": "根据国家法定节假日安排，10 月 1 日至 10 月 7 日放假调休，共 7 天。请各部门提前做好值班与安全工作。",
    },
    {
        "id": 2,
        "title": "第三季度信息安全培训报名",
        "category": "安全",
        "date": "2026-10-12",
        "content": "信息安全管理部将于 10 月 20 日组织第三季度信息安全培训，请各部门同事于 10 月 16 日前完成报名。",
    },
    {
        "id": 3,
        "title": "办公区网络设备升级维护",
        "category": "运维",
        "date": "2026-10-25",
        "content": "10 月 26 日 22:00 至次日 02:00 对 3F/5F 办公区网络设备进行升级，期间可能出现短时断网。",
    },
    {
        "id": 4,
        "title": "员工体检安排",
        "category": "人事",
        "date": "2026-11-02",
        "content": "本年度员工体检定于 11 月 10 日至 11 月 21 日，请通过人力资源系统预约。",
    },
]

ROOMS = [
    {"id": 1, "name": "星河厅", "floor": "3F", "capacity": 12, "equipment": "投影 / 视频会议"},
    {"id": 2, "name": "远山厅", "floor": "5F", "capacity": 8, "equipment": "电视 / 白板"},
    {"id": 3, "name": "云台厅", "floor": "6F", "capacity": 20, "equipment": "LED 屏 / 视频会议"},
    {"id": 4, "name": "小寒厅", "floor": "2F", "capacity": 4, "equipment": "白板"},
]

SETTINGS = {
    "site_name": "JS 办公门户",
    "maintenance": False,
    "session_timeout": 480,
    "allow_register": False,
}

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def decrypt_text(value):
    if not isinstance(value, str) or not value:
        raise ValueError("empty ciphertext")
    raw = base64.b64decode(value, validate=True)
    if not raw or len(raw) % AES.block_size != 0:
        raise ValueError("invalid block length")
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    plain = unpad(cipher.decrypt(raw), AES.block_size)
    return plain.decode("utf-8")


def make_token(user):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["username"],
        "role": user["role"],
        "name": user["name"],
        "iat": now,
        "exp": now + timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    if not token:
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    return get_db().execute(
        "SELECT * FROM users WHERE username = ?", (payload.get("sub"),)
    ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify(error="未登录或登录已过期"), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify(error="未登录或登录已过期"), 401
        if user["role"] != "admin":
            return jsonify(error="无权访问该资源"), 403
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def public_user(user, include_role=True):
    data = {
        "id": user["id"],
        "username": user["username"],
        "name": user["name"],
        "department": user["department"],
        "phone": user["phone"],
        "email": user["email"],
        "title": user["title"],
    }
    if include_role:
        data["role"] = user["role"]
    return data


@app.get("/api/health")
def health():
    return jsonify(ok=True, service="portal")


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    login_type = data.get("type")
    if login_type not in (LOGON_STANDARD, LOGON_TEST_NIL):
        return jsonify(error="不支持的登录类型"), 400

    try:
        username = decrypt_text(data.get("user"))
        password = decrypt_text(data.get("password"))
    except Exception:
        return jsonify(error="请求格式错误"), 400

    user = get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()

    if login_type == LOGON_TEST_NIL:
        if user is None or not user["sso_enabled"]:
            return jsonify(error="该账号未开通免密登录"), 403
    else:
        if user is None:
            return jsonify(error="账号或密码错误"), 401
        try:
            valid = check_password_hash(user["password_hash"], password)
        except Exception:
            valid = False
        if not valid:
            return jsonify(error="账号或密码错误"), 401

    token = make_token(user)
    return jsonify(token=token, user=public_user(user))


@app.get("/api/me")
@login_required
def me():
    return jsonify(user=public_user(g.current_user))


@app.get("/api/contacts")
@login_required
def contacts():
    rows = get_db().execute(
        "SELECT id, username, name, department, phone, email, title "
        "FROM users ORDER BY id"
    ).fetchall()
    return jsonify(contacts=[dict(row) for row in rows])


@app.get("/api/announcements")
@login_required
def announcements():
    return jsonify(announcements=ANNOUNCEMENTS)


@app.get("/api/rooms")
@login_required
def rooms():
    return jsonify(rooms=ROOMS)


@app.post("/api/rooms/book")
@login_required
def book_room():
    data = request.get_json(silent=True) or {}
    try:
        room_id = int(data.get("room_id"))
    except (TypeError, ValueError):
        return jsonify(error="请选择会议室"), 400
    room = next((item for item in ROOMS if item["id"] == room_id), None)
    if room is None:
        return jsonify(error="会议室不存在"), 404

    date = data.get("date")
    start = data.get("start")
    end = data.get("end")
    subject = data.get("subject")
    if not isinstance(date, str) or not isinstance(start, str) or not isinstance(end, str):
        return jsonify(error="请填写完整的预订时间"), 400
    if len(date) != 10 or len(start) != 5 or len(end) != 5:
        return jsonify(error="时间格式不正确"), 400
    if start >= end:
        return jsonify(error="结束时间必须晚于开始时间"), 400
    if not isinstance(subject, str) or not subject.strip():
        subject = "未命名会议"
    subject = subject.strip()[:60]

    booking_id = "BK" + datetime.now().strftime("%Y%m%d") + uuid.uuid4().hex[:6].upper()
    return jsonify(
        ok=True,
        booking_id=booking_id,
        room=room["name"],
        subject=subject,
        message="预订申请已提交",
    )


@app.get("/api/admin/overview")
@admin_required
def admin_overview():
    total_users = get_db().execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    log_count = 0
    if LOG_DIR.is_dir():
        log_count = sum(1 for item in LOG_DIR.iterdir() if item.is_file())
    uptime_seconds = int(time.time() - START_TIME)
    hours, remainder = divmod(uptime_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return jsonify(
        users=total_users,
        logs=log_count,
        hostname=socket.gethostname(),
        server_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        uptime=f"{hours}h {minutes}m {seconds}s",
        version="v2.3.1",
    )


@app.get("/api/admin/users")
@admin_required
def admin_users():
    rows = get_db().execute(
        "SELECT id, username, name, department, phone, email, title, role, sso_enabled "
        "FROM users ORDER BY id"
    ).fetchall()
    return jsonify(users=[dict(row) for row in rows])


@app.get("/api/admin/settings")
@admin_required
def admin_get_settings():
    return jsonify(settings=SETTINGS)


@app.post("/api/admin/settings")
@admin_required
def admin_save_settings():
    data = request.get_json(silent=True) or {}

    site_name = data.get("site_name")
    if isinstance(site_name, str) and site_name.strip():
        SETTINGS["site_name"] = site_name.strip()[:64]

    session_timeout = data.get("session_timeout")
    if isinstance(session_timeout, int) and 5 <= session_timeout <= 1440:
        SETTINGS["session_timeout"] = session_timeout

    if isinstance(data.get("maintenance"), bool):
        SETTINGS["maintenance"] = data["maintenance"]
    if isinstance(data.get("allow_register"), bool):
        SETTINGS["allow_register"] = data["allow_register"]

    return jsonify(ok=True, settings=SETTINGS)


@app.get("/api/admin/logs")
@admin_required
def admin_logs():
    files = []
    if LOG_DIR.is_dir():
        for item in sorted(LOG_DIR.iterdir(), key=lambda p: p.name):
            if item.is_file():
                stat = item.stat()
                files.append(
                    {
                        "name": item.name,
                        "size": stat.st_size,
                        "mtime": datetime.fromtimestamp(stat.st_mtime).strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                    }
                )
    return jsonify(dir=str(LOG_DIR), files=files)


@app.get("/api/admin/logs/download")
@admin_required
def admin_log_download():
    name = request.args.get("name", "")
    safe_name = os.path.basename(name)
    if not safe_name:
        return jsonify(error="缺少文件名"), 400
    path = LOG_DIR / safe_name
    try:
        if not path.is_file():
            return jsonify(error="日志文件不存在"), 404
        return send_file(path, as_attachment=True, download_name=safe_name)
    except Exception:
        return jsonify(error="日志文件不存在"), 404


@app.post("/api/admin/ntp/sync")
@admin_required
def admin_ntp_sync():
    data = request.get_json(silent=True) or {}
    server = data.get("server")
    if not isinstance(server, str) or not server.strip():
        return jsonify(error="请输入 NTP 服务器地址"), 400
    server = server.strip()
    try:
        subprocess.Popen(
            f"/usr/local/bin/ntp-sync {server}",
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        return jsonify(ok=False, message="同步任务提交失败"), 500
    return jsonify(ok=True, message="同步任务已提交")


@app.get("/")
def index():
    return send_from_directory(str(STATIC_DIR), "index.html")


@app.get("/<path:path>")
def spa(path):
    if path.startswith("api/"):
        return jsonify(error="Not Found"), 404
    try:
        return send_from_directory(str(STATIC_DIR), path)
    except NotFound:
        return send_from_directory(str(STATIC_DIR), "index.html")


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        debug=False,
    )
