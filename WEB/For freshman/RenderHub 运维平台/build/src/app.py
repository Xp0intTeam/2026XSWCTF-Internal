"""公告渲染工坊 —— 登录(图片验证码 + SQL 注入)+ SSTI(有回显,滑块验证码)。

链条:登录(图片验证码防脚本爆破,老账号系统存在万能密码注入) ->
GET /api/captcha/slide/generate 出题 -> 用户拖滑块 ->
POST /api/captcha/slide/verify 校验成功签发一次性 token ->
POST /render 凭 token 提交模板(每次提交消耗一个 token,需重新滑)。
渲染结果原样回显;语法/运行错误返回错误信息,方便定位。
"""
import os
import secrets
import sqlite3
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, render_template_string, request, session
from jinja2 import TemplateSyntaxError

import captcha

app = Flask(__name__)
app.secret_key = os.urandom(32)

MAX_TPL_LEN = 300

# 老账号系统(从原运维后台迁移沿用)
_db = sqlite3.connect(":memory:", check_same_thread=False)
_db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT)")
_db.execute("INSERT INTO users VALUES (1, 'admin', ?, 'admin')", (secrets.token_urlsafe(24),))
_db.execute("INSERT INTO users VALUES (2, 'motd_op', ?, 'operator')", (secrets.token_urlsafe(24),))
_db.commit()


def login_required(page: bool):
    def deco(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not session.get("user"):
                if page:
                    return redirect("/login")
                return jsonify(code=1, message="登录已失效,请重新登录"), 401
            return f(*args, **kwargs)
        return wrapper
    return deco


@app.get("/login")
def login_page():
    return render_template("login.html")


@app.get("/login/captcha")
def login_captcha():
    try:
        return jsonify(code=0, **captcha.new_image())
    except Exception as exc:  # noqa: BLE001
        return jsonify(code=1, message=f"captcha generate failed: {exc}"), 500


@app.post("/login")
def login_post():
    if not captcha.verify_image(request.form.get("captcha_id", ""), request.form.get("captcha_text", "")):
        return jsonify(code=1, message="验证码错误或已过期"), 400

    username = request.form.get("username", "")
    password = request.form.get("password", "")
    sql = ("SELECT id, username, role FROM users "
           "WHERE username='%s' AND password='%s'" % (username, password))
    row = _db.execute(sql).fetchone()
    if not row:
        return jsonify(code=1, message="用户名或密码错误"), 401
    session["user"] = row[1]
    session["role"] = row[2]
    return jsonify(code=0, message="ok")


@app.get("/")
@login_required(page=True)
def index():
    return render_template("index.html", user=session.get("user"))


@app.get("/api/captcha/slide/generate")
@login_required(page=False)
def captcha_generate():
    try:
        return jsonify(code=0, **captcha.new_slide())
    except Exception as exc:  # noqa: BLE001
        return jsonify(code=1, message=f"captcha generate failed: {exc}"), 500


@app.post("/api/captcha/slide/verify")
@login_required(page=False)
def captcha_verify():
    key = request.form.get("key", "")
    point = request.form.get("point", "")
    try:
        x_str, y_str = point.split(",")
        x, y = int(x_str), int(y_str)
    except ValueError:
        return jsonify(code=1, message="invalid point"), 400
    token = captcha.verify_slide(key, x, y)
    if token is None:
        return jsonify(code=1, message="验证失败,请重试"), 400
    return jsonify(code=0, message="Verification successful", token=token)


@app.post("/render")
@login_required(page=False)
def render():
    if not captcha.consume_token(request.form.get("token", "")):
        return jsonify(code=1, message="请先完成滑块验证,每次提交都需要重新验证"), 403

    tpl = request.form.get("tpl", "")
    if not tpl.strip():
        return jsonify(code=1, message="模板内容不能为空"), 400
    if len(tpl) > MAX_TPL_LEN:
        return jsonify(code=1, message=f"模板长度不能超过 {MAX_TPL_LEN} 字符"), 400

    try:
        result = render_template_string(tpl)
    except TemplateSyntaxError as exc:
        return jsonify(code=1, message=f"模板语法错误(第 {exc.lineno} 行): {exc.message}")
    except Exception as exc:  # noqa: BLE001
        return jsonify(code=1, message=f"渲染出错: {type(exc).__name__}: {exc}")
    return jsonify(code=0, result=result, message="渲染完成")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, threaded=True)
