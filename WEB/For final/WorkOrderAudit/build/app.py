"""《工单审核系统》—— 采购工单审核与邮件通知平台。

单进程 Flask + SQLite：站内模拟收件箱、受限模板渲染、每 20 秒一次的模拟审批任务。
"""

from __future__ import annotations

import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from sandbox import MAX_TEMPLATE_BYTES, render_template_safe

USERNAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,23}$")
APPROVAL_THRESHOLD_CENTS = db.APPROVAL_THRESHOLD_CENTS
RESET_TOKEN_MINUTES = db.RESET_TOKEN_MINUTES

TRIGGER_RESET = "密码找回"
TRIGGER_TICKET = "工单通知"

# 模板库目录：「模板来源」里相对名的解析基准（绝对路径不受影响）。
TEMPLATE_DIR = os.environ.get("TEMPLATE_DIR", "/srv/workorder/mail_templates")
# 来源文件单次读取上限，与模板静态上限保持一致。
MAX_SOURCE_BYTES = MAX_TEMPLATE_BYTES

STATUS_LABELS = {
    "pending": "待审批",
    "processing": "审批中",
    "approved": "已批准",
    "rejected": "已退回",
}


class RateLimiter:
    """按 key 的滑动窗口限频（默认 10 秒内最多 5 次）。"""

    def __init__(self, limit: int = 5, window: float = 10.0) -> None:
        self.limit = int(limit)
        self.window = float(window)
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        moment = time.monotonic() if now is None else float(now)
        with self._lock:
            recent = [item for item in self._hits.get(key, []) if moment - item < self.window]
            if len(recent) >= self.limit:
                self._hits[key] = recent
                return False
            recent.append(moment)
            self._hits[key] = recent
            return True

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


def create_app(
    db_path: str | None = None,
    start_scheduler: bool = True,
    approval_interval: float | None = None,
) -> Flask:
    path = db.resolve_db_path(db_path)
    db.init_db(path)

    app = Flask(__name__)
    # 会话签名密钥只存在进程内存，不落 SQLite：
    # 这样「模板来源读 /data/app.db」拿不到可伪造会话的签名密钥。
    # 代价是进程重启后旧会话失效（单 worker 部署，可接受）。
    secret_key = secrets.token_urlsafe(32)

    if approval_interval is None:
        try:
            approval_interval = float(os.environ.get("APPROVAL_INTERVAL_SECONDS", "20"))
        except (TypeError, ValueError):
            approval_interval = 20.0
    approval_interval = max(1.0, float(approval_interval))

    app.config.update(
        SECRET_KEY=secret_key,
        DB_PATH=path,
        APPROVAL_INTERVAL=approval_interval,
        TEMPLATE_DIR=TEMPLATE_DIR,
        MAX_CONTENT_LENGTH=96 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.reset_limiter = RateLimiter(5, 10.0)
    app.ticket_limiter = RateLimiter(5, 10.0)
    app.jinja_env.filters["ts"] = db.format_timestamp

    # ------------------------------------------------------------------ 基础帮手
    def _conn():
        return db.connect(path)

    def _current_user():
        user_id = session.get("uid")
        if not user_id:
            return None
        conn = _conn()
        try:
            return db.user_by_id(conn, int(user_id))
        finally:
            conn.close()

    def _login_user(user) -> None:
        session.clear()
        session["uid"] = int(user["id"])
        session["username"] = user["username"]
        session["role"] = user["role"]

    def _deliver(conn, recipient: str, subject: str, body: str, trigger_path: str) -> int:
        cursor = conn.execute(
            "INSERT INTO outbox_emails (recipient_mailbox, subject, body, trigger_path, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (recipient, subject, body, trigger_path, db.now_iso()),
        )
        conn.commit()
        return int(cursor.lastrowid)

    def _read_template_source(raw: str) -> tuple[str | None, str]:
        """读取自定义邮件正文模板文件，返回 (正文模板, 状态说明)。

        空串表示未指定外部模板，返回 (None, ...) 让调用方使用内置正文模板。
        """
        if not raw:
            return None, "当前使用系统内置默认模板。"
        candidate = os.path.join(app.config["TEMPLATE_DIR"], raw)
        if not os.path.isfile(candidate):
            # 只接受常规文件：目录、FIFO、字符设备一律当不可读，
            # 避免指向管道或设备时把 worker 线程挂死。
            return None, "模板文件不可读：%s（不是可读的常规文件），将回落内置模板。" % candidate
        try:
            with open(candidate, "rb") as handle:
                payload = handle.read(MAX_SOURCE_BYTES)
        except OSError as exc:
            reason = getattr(exc, "strerror", None) or "读取失败"
            return None, "模板文件不可读：%s（%s），将回落内置模板。" % (candidate, reason)
        return payload.decode("utf-8", "replace"), "已加载模板文件：%s（%d 字节）。" % (
            candidate,
            len(payload),
        )

    def _client_ip() -> str:
        return request.remote_addr or "0.0.0.0"

    def _base_url() -> str:
        return request.url_root.rstrip("/")

    @app.context_processor
    def inject_globals():
        return {"staff_mailbox": db.STAFF_MAILBOX}

    # -------------------------------------------------------------- 响应安全头
    @app.after_request
    def protect_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        return response

    # ------------------------------------------------------------- 定时审批任务
    def process_pending_tickets() -> int:
        """幂等地把 pending 工单推进到 approved / rejected，并发出一次通知。

        先以 ``status='pending'`` 为条件原子认领（并发/重复调用只会有一方拿到行），
        再审批、渲染、投递、记日志。
        """
        processed = 0
        conn = _conn()
        try:
            pending_ids = [
                row["id"]
                for row in conn.execute("SELECT id FROM tickets WHERE status = 'pending' ORDER BY id")
            ]
            conn.commit()  # 结束读事务，后续认领语句都能看到最新提交
            template = db.active_template(conn)
            admin_user = db.admin_service_account(conn)
            source_path = db.get_template_source(conn)
            conn.commit()

            for ticket_id in pending_ids:
                try:
                    claim = conn.execute(
                        "UPDATE tickets SET status = 'processing' WHERE id = ? AND status = 'pending'",
                        (ticket_id,),
                    )
                    conn.commit()
                except sqlite3.OperationalError:
                    conn.rollback()
                    continue
                if claim.rowcount != 1:
                    continue

                ticket = conn.execute(
                    "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
                ).fetchone()
                applicant = db.user_by_id(conn, int(ticket["user_id"])) if ticket else None
                conn.commit()  # 读完立刻结束读事务，避免长快照卡住其他写入方
                if ticket is None:
                    continue

                approved = int(ticket["amount_cents"]) <= APPROVAL_THRESHOLD_CENTS
                new_status = "approved" if approved else "rejected"
                note = (
                    "金额未超过 %d 分，系统自动批准。" % APPROVAL_THRESHOLD_CENTS
                    if approved
                    else "金额超过 %d 分，系统自动退回。" % APPROVAL_THRESHOLD_CENTS
                )
                conn.execute(
                    "UPDATE tickets SET status = ?, decision_note = ?, processed_at = ? WHERE id = ?",
                    (new_status, note, db.now_iso(), ticket_id),
                )
                conn.commit()

                context = {
                    "ticket": {
                        "id": int(ticket["id"]),
                        "title": ticket["title"],
                        "amount": int(ticket["amount_cents"]),
                        "note": note,
                        "status": new_status,
                    },
                    "operator": {
                        "name": "Admin",
                        "role": "admin",
                        "mailbox": admin_user["mailbox"] if admin_user else db.ADMIN_MAILBOX,
                    },
                }

                if template is None:
                    processed += 1
                    continue

                # 正文：设置了「模板来源」就读该文件，否则用内置正文模板。
                # 来源是运维侧文件，不经过静态语法校验，渲染仍走同一套变量白名单。
                source_text, _ = _read_template_source(source_path)
                body_tpl = template["body_tpl"] if source_text is None else source_text

                subject, _ = render_template_safe(template["subject_tpl"], context)
                body, _ = render_template_safe(body_tpl, context)

                recipient = applicant["mailbox"] if applicant else ""
                if recipient:
                    _deliver(conn, recipient, subject, body, TRIGGER_TICKET)
                processed += 1
        finally:
            conn.close()
        return processed

    app.process_pending_tickets = process_pending_tickets

    if start_scheduler:
        stop_event = threading.Event()

        def _loop() -> None:
            while not stop_event.wait(app.config["APPROVAL_INTERVAL"]):
                try:
                    process_pending_tickets()
                except Exception:  # 巡检线程不允许把整站带下去
                    continue

        app.scheduler_stop = stop_event
        app.scheduler_thread = threading.Thread(
            target=_loop, name="workorder-approval", daemon=True
        )
        app.scheduler_thread.start()

    # ------------------------------------------------------------------- 首页
    @app.route("/")
    def index():
        return render_template(
            "index.html",
            user=_current_user(),
            threshold=APPROVAL_THRESHOLD_CENTS,
            interval=int(app.config["APPROVAL_INTERVAL"]),
            staff_name=db.STAFF_USERNAME,
            mail_domain=db.MAIL_DOMAIN,
            reset_minutes=RESET_TOKEN_MINUTES,
        )

    # --------------------------------------------------------------- 注册/登录
    @app.route("/register", methods=("GET", "POST"))
    def register():
        if _current_user() is not None:
            return redirect(url_for("index"))
        error = None
        username = ""
        if request.method == "POST":
            username = (request.form.get("username") or "").strip().lower()
            password = request.form.get("password") or ""
            confirm = request.form.get("confirm_password") or ""
            if not USERNAME_RE.match(username):
                error = "账号需为 3–24 位、以小写字母开头的字母/数字/下划线组合。"
            elif len(password) < 6:
                error = "口令至少 6 位。"
            elif password != confirm:
                error = "两次输入的口令不一致。"
            else:
                mailbox = "%s@%s" % (username, db.MAIL_DOMAIN)
                conn = _conn()
                try:
                    taken = conn.execute(
                        "SELECT 1 FROM users WHERE username = ? OR mailbox = ?",
                        (username, mailbox),
                    ).fetchone()
                    if taken:
                        error = "该账号或站内地址已被占用。"
                    else:
                        db.create_user(
                            conn, username, password, role="applicant", mailbox=mailbox
                        )
                        conn.commit()
                        created = db.user_by_username(conn, username)
                finally:
                    conn.close()
                if not error and created is not None:
                    _login_user(created)
                    return redirect(url_for("inbox"))
        return render_template("register.html", user=None, error=error, username=username,
                               mail_domain=db.MAIL_DOMAIN)

    @app.route("/login", methods=("GET", "POST"))
    def login():
        if _current_user() is not None:
            return redirect(url_for("index"))
        error = None
        username = ""
        if request.method == "POST":
            username = (request.form.get("username") or "").strip().lower()
            password = request.form.get("password") or ""
            conn = _conn()
            try:
                candidate = db.user_by_username(conn, username)
            finally:
                conn.close()
            if candidate is None or not check_password_hash(candidate["password_hash"], password):
                error = "账号或口令不正确。"
            else:
                _login_user(candidate)
                return redirect(url_for("inbox"))
        return render_template("login.html", user=None, error=error, username=username)

    @app.route("/logout", methods=("POST",))
    def logout():
        session.clear()
        return redirect(url_for("index"))

    # --------------------------------------------------------------- 密码找回
    def _issue_reset(account: str, notify_mailbox: str) -> dict:
        """为 account 签发一次性票据，并按 notify_mailbox 投递回执。

        注意：只校验 notify_mailbox 是否为系统内已登记地址，不校验它与 account 的归属关系
        —— 这是本题第一段的业务缺陷，刻意保留。
        """
        raw_account = account.strip().lower()
        mail_suffix = "@" + db.MAIL_DOMAIN
        normalized_account = (
            raw_account[: -len(mail_suffix)] if raw_account.endswith(mail_suffix) else raw_account
        )
        normalized_mailbox = notify_mailbox.strip().lower()
        result = {
            "ok": False,
            "message": "",
            "account": normalized_account,
            "mailbox": normalized_mailbox,
            "request_id": "—",
        }

        if not normalized_account:
            result["message"] = "请输入要重置密码的账号。"
            return result

        conn = _conn()
        try:
            target = db.user_by_username(conn, normalized_account)
            effective_mailbox = normalized_mailbox
            if not effective_mailbox:
                effective_mailbox = target["mailbox"] if target is not None else "%s@%s" % (normalized_account, db.MAIL_DOMAIN)
            result["mailbox"] = effective_mailbox

            owner = db.user_by_mailbox(conn, effective_mailbox)
            if not effective_mailbox.endswith(mail_suffix) or owner is None:
                if target is None and not normalized_mailbox:
                    # 仅填不存在的账号且未指定异常邮箱时，返回统一受理提示避免枚举。
                    result["ok"] = True
                    result["request_id"] = "REQ-%s" % secrets.token_hex(3).upper()
                    result["message"] = (
                        "已受理找回请求：若账号「%s」存在且支持自助找回，一次性重置票据将投递至「%s」。"
                        % (normalized_account, effective_mailbox)
                    )
                    return result
                result["message"] = "投递地址必须是系统内已登记的 @mail.local 地址，本次请求已拒绝。"
                return result

            if target is None:
                # 不细化失败原因，避免账号枚举。
                result["ok"] = True
                result["request_id"] = "REQ-%s" % secrets.token_hex(3).upper()
                result["message"] = (
                    "已受理找回请求：若账号「%s」存在且支持自助找回，一次性重置票据将投递至「%s」。"
                    % (normalized_account, effective_mailbox)
                )
                return result

            if not int(target["can_self_reset"]):
                result["message"] = "该账号不支持自助找回。"
                return result

            token = secrets.token_urlsafe(32)
            created_at = db.now_iso()
            expires_at = (
                datetime.now(timezone.utc).replace(microsecond=0)
                + timedelta(minutes=RESET_TOKEN_MINUTES)
            ).isoformat()
            conn.execute(
                "INSERT INTO reset_tokens (token, user_id, deliver_mailbox, expires_at, used_at, created_at) "
                "VALUES (?, ?, ?, ?, NULL, ?)",
                (token, int(target["id"]), effective_mailbox, expires_at, created_at),
            )
            conn.commit()

            link = "%s/reset/%s" % (_base_url(), token)
            body = (
                "密码找回回执\n"
                "\n"
                "- 为账号 %s 签发一次性重置票据。\n"
                "- 本邮件投递地址 %s（登记人 %s）。\n"
                "- 票据 %d 分钟内有效，仅可使用一次，失效时间 %s。\n"
                "\n"
                "重置链接：%s\n"
                "\n"
                "如非本人操作，请忽略本邮件。\n"
                "本邮件由系统自动发送，请勿回复。\n"
                % (
                    target["username"],
                    effective_mailbox,
                    owner["username"],
                    RESET_TOKEN_MINUTES,
                    db.format_timestamp(expires_at),
                    link,
                )
            )
            subject = "【密码找回】为账号 %s 签发的一次性重置票据" % target["username"]
            mail_id = _deliver(conn, effective_mailbox, subject, body, TRIGGER_RESET)

            result["ok"] = True
            result["request_id"] = "MAIL-%06d" % mail_id
            result["message"] = "已为账号「%s」生成一次性重置票据，投递至「%s」（请求编号 %s）。" % (
                target["username"],
                effective_mailbox,
                result["request_id"],
            )
            return result
        finally:
            conn.close()

    @app.route("/reset", methods=("GET", "POST"))
    def reset_request():
        user = _current_user()
        default_mailbox = user["mailbox"] if user is not None else ""
        account = ""
        notify_mailbox = default_mailbox
        result = None

        if request.method == "POST":
            account = (request.form.get("account") or "").strip()
            notify_mailbox = (request.form.get("notify_mailbox") or "").strip()
            if not app.reset_limiter.allow(_client_ip()):
                result = {
                    "ok": False,
                    "message": "找回请求过于频繁：同一来源 10 秒内最多 5 次，请稍后再试。",
                    "account": account,
                    "mailbox": notify_mailbox,
                    "request_id": "—",
                }
                return (
                    render_template(
                        "reset.html",
                        user=user,
                        account=account,
                        notify_mailbox=notify_mailbox,
                        result=result,
                        reset_minutes=RESET_TOKEN_MINUTES,
                        mail_domain=db.MAIL_DOMAIN,
                    ),
                    429,
                )
            result = _issue_reset(account, notify_mailbox)

        return render_template(
            "reset.html",
            user=user,
            account=account,
            notify_mailbox=notify_mailbox if request.method == "POST" else default_mailbox,
            result=result,
            reset_minutes=RESET_TOKEN_MINUTES,
            mail_domain=db.MAIL_DOMAIN,
        )

    @app.route("/reset/<token>", methods=("GET", "POST"))
    def reset_confirm(token):
        user = _current_user()
        invalid = {
            "user": user,
            "token": token,
            "error": "票据无效、已使用或已过期，请重新发起密码找回。",
            "reset_minutes": RESET_TOKEN_MINUTES,
        }

        conn = _conn()
        try:
            row = conn.execute(
                "SELECT * FROM reset_tokens WHERE token = ?", (token,)
            ).fetchone()
            if row is None or row["used_at"] or db.is_expired(row["expires_at"]):
                return render_template("reset_confirm.html", **invalid), 400

            target = db.user_by_id(conn, int(row["user_id"]))
            if target is None:
                return render_template("reset_confirm.html", **invalid), 400

            if request.method == "GET":
                return render_template(
                    "reset_confirm.html",
                    user=user,
                    token=token,
                    error=None,
                    username=target["username"],
                    expires_at=row["expires_at"],
                    reset_minutes=RESET_TOKEN_MINUTES,
                )

            password = request.form.get("password") or ""
            confirm = request.form.get("confirm_password") or ""
            if len(password) < 6:
                return render_template(
                    "reset_confirm.html",
                    user=user,
                    token=token,
                    error="新口令至少 6 位。",
                    username=target["username"],
                    expires_at=row["expires_at"],
                    reset_minutes=RESET_TOKEN_MINUTES,
                ), 400
            if password != confirm:
                return render_template(
                    "reset_confirm.html",
                    user=user,
                    token=token,
                    error="两次输入的新口令不一致。",
                    username=target["username"],
                    expires_at=row["expires_at"],
                    reset_minutes=RESET_TOKEN_MINUTES,
                ), 400

            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(password), int(target["id"])),
            )
            conn.execute(
                "UPDATE reset_tokens SET used_at = ? WHERE token = ?", (db.now_iso(), token)
            )
            conn.commit()
            return render_template(
                "reset_confirm.html",
                user=user,
                token=token,
                error=None,
                username=target["username"],
                expires_at=row["expires_at"],
                done=True,
                reset_minutes=RESET_TOKEN_MINUTES,
            )
        finally:
            conn.close()

    # ------------------------------------------------------------- 站内收件箱
    @app.route("/inbox")
    def inbox():
        user = _current_user()
        if user is None:
            return redirect(url_for("login"))
        conn = _conn()
        try:
            mails = conn.execute(
                "SELECT * FROM outbox_emails WHERE recipient_mailbox = ? "
                "ORDER BY id DESC LIMIT 100",
                (user["mailbox"],),
            ).fetchall()
        finally:
            conn.close()
        return render_template("inbox.html", user=user, mails=mails, mail_domain=db.MAIL_DOMAIN)

    # --------------------------------------------------------------- 工单中心
    @app.route("/tickets", methods=("GET", "POST"))
    def tickets():
        user = _current_user()
        if user is None:
            return redirect(url_for("login"))
        if user["role"] != "applicant":
            return (
                render_template(
                    "forbidden.html",
                    user=user,
                    title="403 · 仅申请人可提交采购工单",
                    message=(
                        "值班维护员账号不参与采购申报，请切换到申请人账号提交工单。"
                    ),
                ),
                403,
            )

        error = None
        form = {"title": "", "amount_cents": "", "equipment_list": "", "public_note": ""}
        if request.method == "POST":
            form = {
                "title": (request.form.get("title") or "").strip(),
                "amount_cents": (request.form.get("amount_cents") or "").strip(),
                "equipment_list": (request.form.get("equipment_list") or "").strip(),
                "public_note": (request.form.get("public_note") or "").strip(),
            }
            if not app.ticket_limiter.allow("ticket:%s" % user["id"]):
                error = "提交过于频繁：10 秒内最多 5 次，请稍后再试。"
            elif not form["title"] or len(form["title"]) > 80:
                error = "工单标题必填，且不超过 80 字。"
            elif not form["amount_cents"].isdigit() or not (
                0 <= int(form["amount_cents"]) <= 10_000_000
            ):
                error = "金额需填写 0–10000000 之间的整数（单位：分）。"
            elif not form["equipment_list"] or len(form["equipment_list"]) > 200:
                error = "设备清单必填，且不超过 200 字。"
            elif len(form["public_note"]) > 200:
                error = "对外备注不超过 200 字。"
            else:
                conn = _conn()
                try:
                    conn.execute(
                        "INSERT INTO tickets (user_id, title, amount_cents, equipment_list, "
                        "public_note, status, decision_note, created_at, processed_at) "
                        "VALUES (?, ?, ?, ?, ?, 'pending', NULL, ?, NULL)",
                        (
                            int(user["id"]),
                            form["title"],
                            int(form["amount_cents"]),
                            form["equipment_list"],
                            form["public_note"],
                            db.now_iso(),
                        ),
                    )
                    conn.commit()
                finally:
                    conn.close()
                return redirect(url_for("tickets"))

        conn = _conn()
        try:
            own = conn.execute(
                "SELECT * FROM tickets WHERE user_id = ? ORDER BY id DESC LIMIT 50",
                (int(user["id"]),),
            ).fetchall()
        finally:
            conn.close()
        return render_template(
            "tickets.html",
            user=user,
            error=error,
            form=form,
            tickets=own,
            status_labels=STATUS_LABELS,
            threshold=APPROVAL_THRESHOLD_CENTS,
            interval=int(app.config["APPROVAL_INTERVAL"]),
        )

    # --------------------------------------------------------------- 系统设置
    ALLOWED_PAGE_SIZES = ("10", "20", "50")
    ALLOWED_TIMEZONES = ("Asia/Shanghai", "UTC")
    ALLOWED_RETENTIONS = ("30", "90", "180", "0")
    ALLOWED_DIGEST_HOURS = ("off", "09:00", "18:00")

    @app.route("/staff/settings", methods=("GET", "POST"))
    def staff_settings():
        user = _current_user()
        if user is None or user["role"] != "staff":
            return (
                render_template(
                    "forbidden.html",
                    user=user,
                    title="403 · 需要值班维护员权限",
                    message="需要值班维护员权限（值班账号 %s）。" % db.STAFF_USERNAME,
                ),
                403,
            )

        conn = _conn()
        try:
            settings = db.get_system_settings(conn)
            updated_by, updated_at = db.get_settings_audit(conn)
            source_path = db.get_template_source(conn)
        finally:
            conn.close()

        notice = None
        notice_is_error = False
        form_source_path = source_path

        if request.method == "POST":
            action = (request.form.get("action") or "save_settings").strip()

            if action != "save_settings":
                notice = "未识别的操作。"
                notice_is_error = True
            else:
                full_form = request.form.get("settings_form") == "1"
                candidate_settings = dict(settings)

                def _text_field(name: str, max_len: int) -> None:
                    if name in request.form:
                        candidate_settings[name] = (request.form.get(name) or "").strip()[:max_len]

                def _choice_field(name: str, allowed: tuple[str, ...]) -> None:
                    if name in request.form:
                        val = (request.form.get(name) or "").strip()
                        if val in allowed:
                            candidate_settings[name] = val

                _text_field("dept_name", 40)
                _text_field("contact_info", 80)
                _text_field("sender_display_name", 40)
                _text_field("subject_prefix", 30)
                _text_field("maintenance_note", 120)
                _choice_field("page_size", ALLOWED_PAGE_SIZES)
                _choice_field("timezone_label", ALLOWED_TIMEZONES)
                _choice_field("mail_retention_days", ALLOWED_RETENTIONS)
                _choice_field("digest_hour", ALLOWED_DIGEST_HOURS)

                for flag_key in ("include_decision_note", "archive_copy"):
                    if full_form:
                        candidate_settings[flag_key] = "1" if request.form.get(flag_key) else "0"
                    elif flag_key in request.form:
                        candidate_settings[flag_key] = "1" if request.form.get(flag_key) == "1" else "0"

                raw = (
                    (request.form.get("source_path") or "").strip()
                    if "source_path" in request.form
                    else source_path
                )
                form_source_path = raw
                settings = candidate_settings

                if ".." in raw:
                    notice = "设置未保存：模板文件路径不允许包含 ..。"
                    notice_is_error = True
                elif len(raw) > 200:
                    notice = "设置未保存：模板文件路径长度不超过 200 字符。"
                    notice_is_error = True
                else:
                    conn = _conn()
                    try:
                        updated_at = db.save_system_settings(conn, settings, user["username"])
                        db.set_template_source(conn, raw)
                        conn.commit()
                    finally:
                        conn.close()
                    updated_by = user["username"]
                    source_path = raw
                    notice = "系统设置已保存。"

        _source_text, source_status = _read_template_source(source_path)

        return render_template(
            "staff_settings.html",
            user=user,
            settings=settings,
            updated_by=updated_by,
            updated_at=updated_at,
            source_path=form_source_path,
            source_status=source_status,
            notice=notice,
            notice_is_error=notice_is_error,
        )

    @app.route("/robots.txt")
    def robots_txt():
        return (
            "User-agent: *\nDisallow: /staff/settings\nDisallow: /tickets\n",
            200,
            {"Content-Type": "text/plain; charset=utf-8"},
        )

    @app.route("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
