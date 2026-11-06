#!/usr/bin/env python3
"""
webmail — DBMail Webmail Portal.
Provides a webmail interface communicating with the backend IMAP archive gateway
for mailbox access, message inspection, and administrator archive vault access.

Config via env:
  IMAP_HOST     (default 127.0.0.1)
  IMAP_PORT     (default 10143)
  WEBMAIL_PORT  (default 8000)
  WEBMAIL_BIND  (default 0.0.0.0)
"""
import base64
import hmac
import hashlib
import os
import re
import socket
import time
from functools import wraps

from flask import (Flask, request, session, redirect, url_for,
                   render_template, abort, send_file)

IMAP_HOST = os.environ.get("IMAP_HOST", "127.0.0.1")
IMAP_PORT = int(os.environ.get("IMAP_PORT", "10143"))
WEBMAIL_PORT = int(os.environ.get("WEBMAIL_PORT", "8000"))
WEBMAIL_BIND = os.environ.get("WEBMAIL_BIND", "0.0.0.0")

def get_flag():
    """Resolve dynamic flag: GZCTF_FLAG -> FLAG -> /data/flag.txt -> /flag -> fallback."""
    flag = os.environ.get("GZCTF_FLAG", os.environ.get("FLAG", "")).strip()
    if not flag or flag == "XSWCTF{placeholder_flag}":
        if os.path.exists("/data/flag.txt"):
            try:
                with open("/data/flag.txt", "r") as f:
                    flag = f.read().strip()
            except OSError:
                pass
        elif os.path.exists("/flag"):
            try:
                with open("/flag", "r") as f:
                    flag = f.read().strip()
            except OSError:
                pass
    return flag or "XSWCTF{d1d_y0u_ch3ck_th3_cram_d1g3st_l3n}"

app = Flask(__name__)
app.secret_key = os.environ.get("WEBMAIL_SECRET", "dev-webmail-secret")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=1800,
)


def _valid_cred(s):
    """Reject control characters (incl. CRLF) so the web form can never inject
    extra IMAP commands into the backend LOGIN line."""
    return bool(s) and all(c not in "\r\n" for c in s)


# ---------------------------------------------------------------------------
# Minimal IMAP client (just what a webmail needs)
# ---------------------------------------------------------------------------
class IMAPError(Exception):
    pass


class IMAP:
    def __init__(self, host, port, timeout=8):
        self.host, self.port, self.timeout = host, port, timeout
        self._tag = 0
        self._s = None
        self._f = None  # buffered reader so we never lose lines to recv() chunks

    # -- transport ----------------------------------------------------------
    def _connect(self):
        self._s = socket.create_connection((self.host, self.port),
                                           timeout=self.timeout)
        self._s.settimeout(self.timeout)
        # makefile() buffers and returns exactly one CRLF-terminated line per
        # readline(), regardless of how the kernel coalesced the recv() chunks.
        self._f = self._s.makefile("rb")
        self._read_greeting()

    def _readline(self, timeout=None):
        self._s.settimeout(timeout if timeout is not None else self.timeout)
        try:
            line = self._f.readline()
        except socket.timeout:
            raise IMAPError("IMAP timeout")
        except OSError as e:
            raise IMAPError(f"IMAP connection closed: {e}")
        if not line:
            raise IMAPError("IMAP connection closed")
        return line.rstrip(b"\r\n")

    def _read_greeting(self):
        try:
            line = self._readline(timeout=2)
        except IMAPError:
            line = b""
        return line

    def _send(self, line):
        self._s.sendall(line + b"\r\n")

    def _tag_new(self):
        self._tag += 1
        return f"a{self._tag}".encode()

    # -- commands -----------------------------------------------------------
    def login(self, user, password):
        """Return True if LOGIN succeeds. The connection is left open so the
        caller can immediately issue commands (list/fetch) on it."""
        self._connect()
        if not self.authenticate(user, password):
            try:
                self._s.close()
            except OSError:
                pass
            return False
        return True

    # -- session ------------------------------------------------------------
    def authenticate(self, user, password):
        """Authenticate THIS connection. The webmail client is stateless (one
        IMAP connection per HTTP request), so it must present credentials on
        every connection it opens — exactly like a real webmail backend."""
        tag = self._tag_new()
        self._send(tag + b" LOGIN " + user.encode() + b" " + password.encode())
        end = time.time() + self.timeout + 4
        while time.time() < end:
            try:
                line = self._readline(timeout=end - time.time())
            except IMAPError:
                break
            if line.startswith(tag + b" OK"):
                return True
            if line.startswith(tag + b" NO") or line.startswith(tag + b" BAD"):
                return False
        return False

    def select_inbox(self):
        tag = self._tag_new()
        self._send(tag + b" SELECT INBOX")
        while True:
            line = self._readline()
            if line.startswith(tag):
                return

    def list_messages(self):
        self.select_inbox()
        tag = self._tag_new()
        self._send(tag + b" FETCH 1:* ENVELOPE")
        msgs = []
        while True:
            line = self._readline()
            if line.startswith(tag):
                break
            m = re.match(rb"\* (\d+) FETCH \(ENVELOPE \((.*)\)\)", line)
            if not m:
                continue
            seq = int(m.group(1))
            env = m.group(2).decode("utf-8", "replace")
            fields = re.findall(r'"([^"]*)"', env)
            date = fields[0] if len(fields) > 0 else "-"
            subj = fields[1] if len(fields) > 1 else "(no subject)"
            frm = fields[-1] if fields else "unknown"
            msgs.append({"seq": seq, "date": date, "subject": subj, "from": frm})
        return msgs

    def fetch_body(self, seq):
        self.select_inbox()
        tag = self._tag_new()
        self._send(tag + f" FETCH {seq} BODY[TEXT]".encode())
        parts = []
        while True:
            line = self._readline()
            if line.startswith(tag):
                break
            if line.startswith(b"* ") or line in (b")",):
                if line.startswith(b"* "):
                    parts.append(line)  # keep the FETCH header line
                continue
            parts.append(line)
        # drop the leading "* n FETCH ..." meta line
        body_lines = [p for p in parts if not p.startswith(b"* ")]
        return b"\r\n".join(body_lines).decode("utf-8", "replace")

    def search_subject(self, term):
        # minimal client-side search over ENVELOPE subjects (the mock does not
        # implement SEARCH, so we filter locally)
        term_l = term.lower()
        return [m for m in self.list_messages() if term_l in m["subject"].lower()]

    def close(self):
        try:
            if self._f:
                self._f.close()
        except OSError:
            pass
        try:
            if self._s:
                self._s.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Web routes
# ---------------------------------------------------------------------------
def require_login(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def open_imap():
    """Open + authenticate an IMAP connection for the current session."""
    user = session.get("user")
    password = session.get("pw", "")
    c = IMAP(IMAP_HOST, IMAP_PORT)
    c._connect()
    if not c.authenticate(user, password):
        c.close()
        raise IMAPError("会话已失效，请重新登录")
    return c


@app.after_request
def _security_headers(resp):
    # Hardening headers. The app has no inline scripts and loads no third-party
    # resources, so a strict CSP is safe; it also stops any accidental inline
    # injection in message bodies from ever executing.
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"
    return resp


@app.route("/")
def index():
    return redirect(url_for("mailbox") if session.get("user") else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = request.form.get("user", "").strip()
        password = request.form.get("password", "")
        if not user or not password:
            error = "请输入用户名和密码"
        elif not _valid_cred(user) or not _valid_cred(password):
            error = "用户名或密码包含非法字符"
        else:
            try:
                if IMAP(IMAP_HOST, IMAP_PORT).login(user, password):
                    session.clear()          # rotate: kill any pre-login cookie
                    session.permanent = True
                    session["user"] = user
                    session["pw"] = password
                    return redirect(url_for("mailbox"))
                error = "登录失败：用户名或密码错误"
            except IMAPError as e:
                error = f"邮箱服务异常：{e}"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/mailbox")
@require_login
def mailbox():
    try:
        c = open_imap()
        msgs = c.list_messages()
        c.close()
    except IMAPError as e:
        return render_template("error.html", error=f"读取邮箱失败：{e}"), 502
    return render_template("mailbox.html", user=session["user"], messages=msgs)


@app.route("/message/<int:seq>")
@require_login
def message(seq):
    try:
        c = open_imap()
        body = c.fetch_body(seq)
        c.close()
    except IMAPError as e:
        return render_template("error.html", error=f"读取邮件失败：{e}"), 502
    return render_template("message.html", user=session["user"], seq=seq, body=body)


@app.route("/search")
@require_login
def search():
    q = request.args.get("q", "").strip()
    msgs = []
    if q:
        try:
            c = open_imap()
            msgs = c.search_subject(q)
            c.close()
        except IMAPError as e:
            return render_template("error.html", error=f"搜索失败：{e}"), 502
    return render_template("mailbox.html", user=session["user"], messages=msgs,
                           query=q)


@app.route("/vault")
@require_login
def vault():
    user = session.get("user")
    if user != "postmaster":
        return render_template("error.html",
                               error="权限不足：仅管理员 postmaster 允许访问备份归档库"), 403
    return render_template("vault.html", user=user, flag=get_flag())


@app.route("/app.py")
@app.route("/source")
def source():
    """Serve the client application source code at /app.py."""
    return send_file(
        os.path.join(os.path.dirname(__file__), "app.py"),
        mimetype="text/plain",
        as_attachment=False,
        download_name="app.py"
    )


if __name__ == "__main__":
    app.run(host=WEBMAIL_BIND, port=WEBMAIL_PORT, debug=False)
