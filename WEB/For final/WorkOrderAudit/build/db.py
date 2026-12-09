"""SQLite 持久化层：连接、建表、预置数据与少量查询帮手。"""

from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from werkzeug.security import generate_password_hash

RESET_TOKEN_MINUTES = 15
APPROVAL_THRESHOLD_CENTS = 5000

STAFF_USERNAME = "staff_notify"
STAFF_MAILBOX = "staff_notify@mail.local"
ADMIN_USERNAME = "admin_reviewer"
ADMIN_MAILBOX = "admin_reviewer@mail.local"
MAIL_DOMAIN = "mail.local"

DEFAULT_SUBJECT_TPL = "【采购通知】工单 #{{ ticket.id }} · {{ ticket.status }}"
DEFAULT_BODY_TPL = (
    "申请人你好：\n"
    "\n"
    "你提交的采购工单已完成审批，结果如下。\n"
    "\n"
    "工单编号：{{ ticket.id }}\n"
    "工单标题：{{ ticket.title }}\n"
    "当前状态：{{ ticket.status }}\n"
    "处理说明：{{ ticket.note }}\n"
    "经办人：{{ operator.name }}\n"
    "\n"
    "本邮件由系统自动发送，请勿回复。\n"
)

BEIJING = timezone(timedelta(hours=8))

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    mailbox TEXT NOT NULL UNIQUE,
    can_self_reset INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reset_tokens (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    deliver_mailbox TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    equipment_list TEXT NOT NULL,
    public_note TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    decision_note TEXT,
    created_at TEXT NOT NULL,
    processed_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS mail_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_tpl TEXT NOT NULL,
    body_tpl TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outbox_emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_mailbox TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    trigger_path TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

# 「模板来源」存在 app_meta：空字符串表示使用内置正文模板。
TEMPLATE_SOURCE_KEY = "template_source"
TEMPLATE_SOURCE_AT_KEY = "template_source_at"
SETTINGS_UPDATED_BY_KEY = "settings_updated_by"
SETTINGS_UPDATED_AT_KEY = "settings_updated_at"

DEFAULT_SETTINGS = {
    "dept_name": "XSW 采购部",
    "contact_info": "行政楼 302 · 采购值班台",
    "page_size": "20",
    "timezone_label": "Asia/Shanghai",
    "sender_display_name": "XSW 采购通知服务",
    "subject_prefix": "【采购通知】",
    "include_decision_note": "1",
    "archive_copy": "1",
    "mail_retention_days": "90",
    "digest_hour": "off",
    "maintenance_note": "",
}


def now_iso() -> str:
    """统一使用带 UTC 偏移的 ISO 字符串，便于字符串比较判过期。"""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def format_timestamp(value: str | None) -> str:
    if not value:
        return "—"
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(BEIJING).strftime("%Y-%m-%d %H:%M:%S")


def is_expired(expires_at: str | None, now: str | None = None) -> bool:
    if not expires_at:
        return True
    return str(expires_at) <= (now or now_iso())


def resolve_db_path(db_path: str | None = None) -> str:
    """优先显式参数，其次 DB_PATH，再试可写 /data，最后回退到 build/data。"""
    if db_path:
        target = Path(db_path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        return str(target)

    from_env = os.environ.get("DB_PATH")
    if from_env:
        target = Path(from_env).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        return str(target)

    data_root = Path("/data")
    try:
        if data_root.is_dir() and os.access(str(data_root), os.W_OK):
            return str(data_root / "app.db")
    except OSError:
        pass

    fallback = Path(__file__).resolve().parent / "data" / "app.db"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    return str(fallback)


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM app_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_meta (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def create_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    *,
    role: str = "applicant",
    mailbox: str | None = None,
    can_self_reset: int = 1,
) -> int:
    cursor = conn.execute(
        "INSERT INTO users (username, password_hash, role, mailbox, can_self_reset, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            username,
            generate_password_hash(password),
            role,
            mailbox or ("%s@%s" % (username, MAIL_DOMAIN)),
            int(can_self_reset),
            now_iso(),
        ),
    )
    return int(cursor.lastrowid)


def user_by_username(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def user_by_mailbox(conn: sqlite3.Connection, mailbox: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE mailbox = ?", (mailbox,)).fetchone()


def user_by_id(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def active_template(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM mail_templates ORDER BY id DESC LIMIT 1"
    ).fetchone()


def admin_service_account(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM users WHERE role = 'admin' ORDER BY id LIMIT 1"
    ).fetchone()


def get_template_source(conn: sqlite3.Connection) -> str:
    """返回工单通知正文的来源路径；空串表示用内置正文模板。"""
    return get_meta(conn, TEMPLATE_SOURCE_KEY) or ""


def set_template_source(conn: sqlite3.Connection, value: str) -> None:
    set_meta(conn, TEMPLATE_SOURCE_KEY, value)
    set_meta(conn, TEMPLATE_SOURCE_AT_KEY, now_iso())


def get_system_settings(conn: sqlite3.Connection) -> dict[str, str]:
    settings = dict(DEFAULT_SETTINGS)
    for key in DEFAULT_SETTINGS:
        stored = get_meta(conn, "setting:" + key)
        if stored is not None:
            settings[key] = stored
    return settings


def save_system_settings(
    conn: sqlite3.Connection, values: dict[str, str], updated_by: str
) -> str:
    for key in DEFAULT_SETTINGS:
        if key in values:
            set_meta(conn, "setting:" + key, str(values[key]))
    timestamp = now_iso()
    set_meta(conn, SETTINGS_UPDATED_BY_KEY, updated_by)
    set_meta(conn, SETTINGS_UPDATED_AT_KEY, timestamp)
    return timestamp


def get_settings_audit(conn: sqlite3.Connection) -> tuple[str, str | None]:
    updated_by = get_meta(conn, SETTINGS_UPDATED_BY_KEY) or "system"
    updated_at = get_meta(conn, SETTINGS_UPDATED_AT_KEY)
    if updated_at is None:
        tpl = active_template(conn)
        if tpl is not None:
            updated_at = tpl["updated_at"]
    return updated_by, updated_at


def _seed(conn: sqlite3.Connection) -> None:
    if user_by_username(conn, STAFF_USERNAME) is None:
        create_user(
            conn,
            STAFF_USERNAME,
            secrets.token_urlsafe(18),
            role="staff",
            mailbox=STAFF_MAILBOX,
            can_self_reset=1,
        )
    if user_by_username(conn, ADMIN_USERNAME) is None:
        create_user(
            conn,
            ADMIN_USERNAME,
            secrets.token_urlsafe(24),
            role="admin",
            mailbox=ADMIN_MAILBOX,
            can_self_reset=0,
        )

    if active_template(conn) is None:
        conn.execute(
            "INSERT INTO mail_templates (subject_tpl, body_tpl, updated_by, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (DEFAULT_SUBJECT_TPL, DEFAULT_BODY_TPL, "system", now_iso()),
        )


def init_db(path: str) -> str:
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        _seed(conn)
        conn.commit()
    finally:
        conn.close()
    return path
