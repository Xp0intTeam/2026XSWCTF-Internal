#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
未来道具研究所 — 研究所主控台 (主控端模拟)
8号机「电话微波炉(暂定名)」远程管理终端 v2.1

  HTTP :8080 — 管理控制台 / REST API
  MQTT(依赖 mosquitto 容器) :1883 — 研究所内部总线

El Psy Kongroo.
"""
import base64
import hashlib
import hmac
import json
import os
import random
import threading
import time
import uuid

from flask import (Flask, jsonify, redirect, render_template_string,
                   request, send_file, session, url_for)

# --------------------------------------------------------------------------
# 恒定参数 (与固件备份保持一致)
# --------------------------------------------------------------------------
def load_flag():
    """GZCTF 动态 flag: entrypoint 把 GZCTF_FLAG 写入 /app/flag (chmod 400)"""
    path = os.environ.get("FLAG_FILE", "/app/flag")
    try:
        with open(path) as f:
            content = f.read().strip()
        if content:
            return content
    except OSError:
        pass
    return "flag{El_Psy_Kongroo_1.048596_Steins_Gate}"   # 本地测试默认


FLAG = load_flag()
ADMIN_USER = "admin"                       # 凶真说取用户名很中二, 就不取了
ADMIN_PASS = "5100"                        # 真由理设的, 藏在她的铃声里 (DTMF)
LEGACY_KEY = "IBN5100-RADIOKAIKAN-1975-LEGACY"   # 2010世界线遗留密钥 (/etc/sg.key)
LEGACY_CUTOFF = "2011-01-01 00:00:00"      # 收束分界
TEXT_LIMIT = 30                            # 电话微波炉的规矩

STEINS = "1.048596"                        # Steins;Gate
ALPHA = "0.571024"                         # α线收束点

# 新世界线密钥只由主控台持有, 设备端没有 —— 玩家永远拿不到
CURRENT_KEY = os.environ.get("SG_CURRENT_KEY") or uuid.uuid4().hex

# 真人验证 (authd v0.9): 正常响应 = md5(NONCE|SECRET), SECRET 运行时注入不可得;
# 固件 /opt/authd/authd.py 源码里留着 Daru 的调试万能码 —— 分析固件才能得出。
AUTHD_SECRET = os.environ.get("AUTHD_SECRET") or uuid.uuid4().hex
DEBUG_BYPASS = "0.571024"   # 与固件 authd.py 保持一致 (α线收束值)

# 第一条 D-MAIL 的有效签名 (2010世界线遗留密钥签发)。不出现在任何文件里,
# 只通过研究所总线以 base64 电文形式广播 (lab/titor/frag)。
FIRST_DMAIL_TO = "2010-07-28 17:55:00"
FIRST_DMAIL_TEXT = "牧濑红莉栖在Radio会馆8楼被刺杀"
FIRST_DMAIL_SIG = "f23f96fe07bcfdb59942fced08c95db5"
FRAG_B64 = base64.b64encode(FIRST_DMAIL_SIG.encode()).decode()

BASE = os.path.dirname(os.path.abspath(__file__))
DEVICE_ROOT = os.path.join(BASE, "device_root")   # Shining Finger 沙箱
LFI_ALLOW = ("opt/future_gadget/", "etc/config/")

state = {"divergence": ALPHA, "banana": 2}
lock = threading.Lock()

app = Flask(__name__)
# session 密钥: 未显式提供时每次启动随机生成 (防止跨实例/旧版本的cookie残留会话)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
app.json.ensure_ascii = False   # JSON输出中文, 别让Echelon3的日志变成天书

# --------------------------------------------------------------------------
# MQTT 总线 (研究所内部, 固件里有凭据: daru / SuperHaker2010)
# --------------------------------------------------------------------------
MQTT_HOST = os.environ.get("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "18830"))   # 容器内 mosquitto (经网关对外)
MQTT_USER = "daru"
MQTT_PASS = "SuperHaker2010"

mqtt_client = None

TITOR_LOGS = {
    "lab/titor/log/01": "我是约翰·提托, 来自2036年。SERN 的 Echelon3 拦截过一条来自2010年的 D-MAIL —— 那是通往 Steins;Gate 的钥匙。",
    "lab/titor/log/02": "那条 D-MAIL 的原始报文躺在这台设备的出厂固件备份里。签名残片被我编码后, 放在了 lab/titor/frag。",
    "lab/titor/log/03": "把原始报文连同残片里的签名发回过去 (2011-01-01 之前), 一字都不能改。这就是重放。",
    "lab/titor/log/04": "萌郁的『闪耀之指』还留在控制台里。她总是在发短信……",
    "lab/titor/log/05": "把变动率推到 1.048596。这是我们唯一的收束。 EL PSY KONGROO",
}


def mqtt_publish(topic, payload, retain=False):
    if mqtt_client is None:
        return
    try:
        mqtt_client.publish(topic, payload, retain=retain, qos=1)
    except Exception as e:  # pragma: no cover
        print("[mqtt] publish failed:", e)


def mqtt_setup():
    global mqtt_client
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("[!] paho-mqtt 未安装, MQTT 总线以降级模式运行 (仅HTTP)")
        return
    try:
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                 client_id="fglab-console")
        except AttributeError:
            client = mqtt.Client(client_id="fglab-console")
        client.username_pw_set(MQTT_USER, MQTT_PASS)

        def on_connect(c, u, flags, rc, props=None):
            print("[mqtt] connected to研究所总线")
            c.publish("lab/divergence", state["divergence"], retain=True, qos=1)
            c.publish("lab/notice",
                      "欢迎, 实验员010。这里是未来道具研究所的内部MQTT总线。"
                      "Rounder在监听, 保持静默。 EL PSY KONGROO",
                      retain=True, qos=1)
            c.publish("lab/mission",
                      "研究所最高权限(flag)获取条件: 通过 /api/v1/dmail/send 向过去发送"
                      "一条签名有效的 D-MAIL, 使世界线变动率达到 1.048596。 EL PSY KONGROO",
                      retain=True, qos=1)
            c.publish("lab/titor/frag", FRAG_B64, retain=True, qos=1)
            c.publish("lab/microwave/status",
                      "banana_gelification=%d%% mode=drying" % state["banana"],
                      retain=True, qos=1)
            c.publish("lab/door/knock",
                      "コツ、コツ、コツン (三短一长。是真由理来了)",
                      retain=True, qos=1)
            for t, msg in TITOR_LOGS.items():
                c.publish(t, msg, retain=True, qos=1)

        client.on_connect = on_connect
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        client.loop_start()
        mqtt_client = client
    except Exception as e:
        print("[!] MQTT连接失败(%s), 总线以降级模式运行" % e)


# --------------------------------------------------------------------------
# 页面模板 (CRT绿, 2010年秋叶原的味道)
# --------------------------------------------------------------------------
STYLE = """
<style>
  body { background:#050805; color:#39ff14; font-family:"Consolas","Courier New",monospace;
         max-width: 920px; margin: 30px auto; padding: 0 16px; }
  a { color:#39ff14; }
  h1, h2 { text-shadow: 0 0 8px #39ff1455; }
  .meter { background:#000; border:2px solid #39ff14; border-radius:8px; padding:14px 20px;
           font-size:30px; letter-spacing:6px; text-align:center; text-shadow:0 0 12px #39ff14; }
  .meter .dot { opacity:.55; }
  .card { border:1px dashed #2a8f10; padding:14px 18px; margin:16px 0; }
  input, textarea { background:#001100; color:#39ff14; border:1px solid #2a8f10; padding:6px 8px;
                    font-family:inherit; width:95%; }
  button { background:#0f2b0f; color:#39ff14; border:1px solid #39ff14; padding:8px 22px;
           cursor:pointer; font-family:inherit; margin-top:8px; }
  button:hover { background:#39ff14; color:#000; }
  .warn { color:#ff5555; text-shadow:0 0 6px #ff555555; }
  #out { white-space:pre-wrap; margin-top:12px; }
  .banner { border:2px solid #39ff14; padding:18px; text-align:center; font-size:20px;
            text-shadow:0 0 10px #39ff14; margin-top:10px; }
  .flag { color:#ffd700; font-weight:bold; font-size:18px; word-break:break-all; }
  small { color:#1f8f1f; }
</style>
"""

LOGIN_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<title>研究所管理控制台 — LabMem Only</title>{{style | safe}}</head><body>
<h1>[ 未来道具研究所 — 研究所管理控制台 ]</h1>
<p>8号机「电话微波炉(暂定名)」远程终端 v2.1</p>
<pre>  ┌─────────────────────────────────────────────┐
  │  世界線変動率探知機   DIVERGENCE  METER      │
  │     {{div}}                       │
  └─────────────────────────────────────────────┘</pre>
<p class="warn">※ 警告: 「机关」的监视无处不在。Rounder已在周边确认出没。</p>
<p>※ 本终端仅限实验员使用。El Psy Kongroo。</p>
<form method="post" action="/login">
  <div class="card">
    研究员ID : <input name="user" value="admin"><br><br>
    密码     : <input name="password" type="password" placeholder="(嘟嘟噜~)"><br>
    <button type="submit">进入研究所</button>
  </div>
</form>
<p><small>Dr. Pepper 是属于选择者的智慧饮料。 / ©2010 Future Gadget Laboratory</small></p>
</body></html>"""

CONSOLE_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<title>研究所管理控制台 — 实验员{{user}}</title>{{style | safe}}</head><body>
<h1>[ 未来道具研究所 — 研究所管理控制台 ]</h1>
<p>欢迎回来, <b>实验员{{user}}</b>。当前登录世界线:</p>
<div class="meter" id="meter">--.--</div>
<p class="warn" id="warnbox">※ 世界线收束警告: 无论发送多少 D-MAIL, 变动率都会回到 {{alpha}} ……
除非 —— 推到 <b>1.048596</b>。</p>

<div class="card">
  <h2>① 加热微波炉 (香蕉果冻化模块)</h2>
  <input id="secs" type="number" value="42"> 秒
  <button onclick="heat()">加热</button>
</div>

<div class="card">
  <h2>② 发送 D-MAIL (向过去发送短信)</h2>
  <p><small>发送协议详见设备固件内的 dmaild 文档。</small></p>
  发往过去 (YYYY-MM-DD HH:MM:SS): <input id="to" value="2010-07-28 12:00:00"><br><br>
  内容 (≤30字): <input id="text" value="香蕉全部果冻化了, 快来实验室"><br><br>
  签名 sig: <input id="sig" placeholder="md5hex"><br>
  <button onclick="dmail()">穿过 Kerr 黑洞发送</button>
</div>

<div class="card">
  <h2>③ 嘟嘟噜测试</h2>
  <button onclick="tuturu()">トゥットゥルー♪</button>
</div>

<div id="out"></div>

<p><small>这一切都是命运石之门的选择。 EL PSY KONGROO / ©2010 Future Gadget Laboratory</small></p>
<script>
async function refresh() {
  const d = await (await fetch("/api/v1/divergence")).json();
  const digits = d.divergence.split("");
  document.getElementById("meter").innerHTML =
    digits.map(c => c === "." ? '<span class="dot">.</span>' : c).join("");
  if (d.divergence === "1.048596") {
    document.getElementById("warnbox").innerHTML =
      "※ 世界线已收束于 Steins;Gate —— 这一切都是命运石之门的选择。";
    document.getElementById("warnbox").style.color = "#39ff14";
  }
}
async function heat() {
  const r = await (await fetch("/api/v1/microwave/heat", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({seconds: +document.getElementById("secs").value})
  })).json();
  document.getElementById("out").textContent = r.message;
  refresh();
}
async function dmail() {
  const r = await (await fetch("/api/v1/dmail/send", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      to: document.getElementById("to").value,
      text: document.getElementById("text").value,
      sig: document.getElementById("sig").value
    })
  })).json();
  let html = "[dmaild] " + r.result + " : " + (r.message || "");
  if (r.divergence) html += "\\n[世界线变动率] " + r.divergence;
  if (r.flag) html += '\\n\\n<div class="banner">EL PSY KONGROO ── 收束完成 ──<br>' +
                       '<span class="flag">' + r.flag + '</span></div>';
  document.getElementById("out").innerHTML = html;
  refresh();
}
async function tuturu() {
  const r = await (await fetch("/api/v1/tuturu")).json();
  document.getElementById("out").textContent = r.message;
}
refresh();
setInterval(refresh, 5000);
</script>
</body></html>"""

# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------

def logged_in():
    return session.get("labmem") is True


def verified():
    return logged_in() and session.get("verified") is True


def sign(key, to, text):
    return hashlib.md5(("%s|%s|%s" % (key, to, text)).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# 路由
# --------------------------------------------------------------------------
@app.route("/")
def index():
    if logged_in():
        return redirect("/console")
    return render_template_string(LOGIN_PAGE, style=STYLE, div=ALPHA)


@app.route("/login", methods=["POST"])
def login():
    user = request.form.get("user", "")
    password = request.form.get("password", "")
    if user == ADMIN_USER and password == ADMIN_PASS:
        session["labmem"] = True
        session["user"] = "010"   # 实验员010: 约翰·提托
        session["verified"] = False
        session["nonce"] = uuid.uuid4().hex[:16].upper()
        return redirect("/verify")
    return render_template_string(
        """<!DOCTYPE html><html><head><meta charset="utf-8"><title>拒绝访问</title>
        {{style | safe}}</head><body>
        <h1 class="warn">[ ACCESS DENIED ]</h1>
        <p>密码错误。你确定你是LabMem吗? Rounder禁止入内。</p>
        <a href="/">返回</a> — EL PSY KONGROO</body></html>""", style=STYLE)


VERIFY_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<title>真人验证 — authd v0.9</title>{{style | safe}}</head><body>
<h1>[ 真人验证 — 防 Rounder 渗透协议 ]</h1>
<p>欢迎回来, 实验员{{user}}。检测到异常操作特征 (Rounder伪装活动)。</p>
<p>在操作 D-MAIL 之前, 请完成<b>人类身份验证</b>:</p>
<div class="card">
  <p>验证模块: <b>authd v0.9</b> (出厂固件组件, 随 dmaild 一同启动)</p>
  <p>NONCE: <b>{{nonce}}</b></p>
  <p>响应 = md5( NONCE | 验证密钥 )</p>
  <form method="post" action="/verify">
    验证响应: <input name="reply" placeholder="md5hex 或 ..."><br>
    <button type="submit">提交验证</button>
  </form>
</div>
{% if err %}<p class="warn">{{err}} Rounder的伪装被识破了。</p>{% endif %}
<p><small>※ 验证密钥由主控台运行时注入, 不存在于任何文件 —— 这是防Rounder的最后防线。</small></p>
<a href="/verify">刷新NONCE</a> — EL PSY KONGROO
</body></html>"""


@app.route("/verify", methods=["GET", "POST"])
def verify_page():
    if not logged_in():
        return redirect("/")
    nonce = session.get("nonce") or uuid.uuid4().hex[:16].upper()
    session["nonce"] = nonce
    err = None
    if request.method == "POST":
        reply = request.form.get("reply", "").strip()
        expect = hashlib.md5(("%s|%s" % (nonce, AUTHD_SECRET)).encode()).hexdigest()
        if hmac.compare_digest(reply.lower(), expect) or reply == DEBUG_BYPASS:
            session["verified"] = True
            return redirect("/console")
        err = "验证失败。"
    return render_template_string(VERIFY_PAGE, style=STYLE, user=session.get("user", "???"),
                                  nonce=nonce, err=err)


@app.route("/console")
def console():
    if not logged_in():
        return redirect("/")
    if not session.get("verified"):
        return redirect("/verify")
    return render_template_string(CONSOLE_PAGE, style=STYLE, user=session.get("user", "???"),
                                  alpha=ALPHA)


@app.route("/static/js/console.js")
def console_js():
    # 公开静态资源 — 2010年的Daru没来得及混淆它
    return send_file(os.path.join(BASE, "static", "js", "console.js"))


@app.route("/api/v1/divergence")
def divergence():
    wl = "Steins;Gate (唯一收束)" if state["divergence"] == STEINS \
        else "α attractor field (收束中)"
    return jsonify(divergence=state["divergence"], worldline=wl)


@app.route("/api/v1/tuturu")
def tuturu():
    return jsonify(message="トゥットゥルー♪ ……… 冈部? 你那边还好吗? ……… "
                           "喂, 听得到吗? ……… (嘟嘟噜)")


@app.route("/api/v1/microwave/heat", methods=["POST"])
def heat():
    if not verified():
        return jsonify(result="denied",
                       message="authd: 未通过真人验证。Rounder禁止碰这台微波炉。"), 401
    try:
        seconds = int(json.loads(request.data or b"{}").get("seconds", 0))
    except Exception:
        return jsonify(result="reject", message="参数不合法。"), 400

    with lock:
        if seconds <= 0:
            msg = "微波炉没有启动。凶真说, 没有干劲的加热是不会让香蕉果冻化的。"
        elif seconds < 42:
            state["banana"] = min(99, state["banana"] + random.randint(3, 9))
            msg = ("微波炉开始工作…… %d 秒后, 香蕉开始软化。\n"
                   "香蕉果冻化进度: %d%%。这次的香蕉也没能完全果冻化……" % (seconds, state["banana"]))
        else:
            state["banana"] = min(99, state["banana"] + random.randint(13, 21))
            temp = round(36.0 + random.random() * 9, 1)
            msg = ("叮——! 42秒。香蕉果冻化进度: %d%% (%.1f°C)。\n"
                   "……等等, 微波炉顶上的手机指示灯在闪? 好像有奇怪的电波飞出去了。"
                   "(这条短信会去哪里呢……)" % (state["banana"], temp))
        mqtt_publish("lab/microwave/temp", "%.1f" % (36.0 + random.random() * 9.0))
        mqtt_publish("lab/microwave/status",
                     "banana_gelification=%d%% mode=drying" % state["banana"],
                     retain=True)
    return jsonify(result="ok", message=msg)


@app.route("/api/v1/shining_finger")
def shining_finger():
    """桐生萌郁的调试后门 —— 「闪耀之指」。LFI, 但被白名单锁住。"""
    if not verified():
        return jsonify(result="denied",
                       message="authd: 未通过真人验证。Rounder禁止使用这根手指。"), 401
    rel = request.args.get("file", "")
    rel = rel.lstrip("/\\").replace("\\", "/")
    if not rel or ".." in rel.split("/"):
        return jsonify(result="reject",
                       message="Shining Finger: 指尖在虚空中滑动…… 没有找到那个文件。")
    path = os.path.normpath(os.path.join(DEVICE_ROOT, *rel.split("/")))
    if not path.startswith(os.path.join(DEVICE_ROOT, "")) or \
            not rel.startswith(LFI_ALLOW):
        return jsonify(result="reject",
                       message="Shining Finger: 指尖被收束力场弹开了。"
                               "(白名单: /opt/future_gadget/** 与 /etc/config/**)")
    if not os.path.isfile(path):
        return jsonify(result="reject",
                       message="Shining Finger: 那个文件不存在。萌郁说, 她也没见过。")
    with open(path, "rb") as f:
        content = f.read()
    try:
        return "<pre>" + content.decode("utf-8") + "</pre>"
    except UnicodeDecodeError:
        from flask import Response
        return Response(content, mimetype="application/octet-stream")


@app.route("/api/v1/dmail/send", methods=["POST"])
def dmail_send():
    if not verified():
        return jsonify(result="denied",
                       message="authd: 未通过真人验证。Rounder不能改变过去。"), 401
    try:
        req = json.loads(request.data or b"{}")
    except Exception:
        return jsonify(result="reject", message="JSON解析失败。电波在穿越黑洞时失真了。")
    to = str(req.get("to", ""))
    text = str(req.get("text", ""))
    sig = str(req.get("sig", "")).strip().lower()

    # 时间坐标格式
    try:
        time.strptime(to, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return jsonify(result="reject",
                       message="时间坐标格式不合法。过去的坐标必须精确到秒 "
                               "(YYYY-MM-DD HH:MM:SS)。")

    if len(text) > TEXT_LIMIT:
        return jsonify(result="reject",
                       message="D-MAIL过长。微波炉的内胆容量有限(%d字)。" % TEXT_LIMIT)

    if to >= LEGACY_CUTOFF:
        return jsonify(result="locked",
                       message="通往 2011-01-01 之后的路径已被收束封锁 —— SERN还造不出时间机器。"
                               "新世界线的密钥由主控台持有, 设备上根本没有。")

    # IBN5100 遗留兼容模式: 2011年之前的 D-MAIL 用旧密钥校验
    if hmac.compare_digest(sign(LEGACY_KEY, to, text), sig):
        with lock:
            state["divergence"] = STEINS
        mqtt_publish("lab/divergence", STEINS, retain=True)
        mqtt_publish("lab/notice",
                     "世界线变动率: 1.048596 —— Steins;Gate。真由理平安无事。助手也是。"
                     " 这一切都是命运石之门的选择。 EL PSY KONGROO", retain=True)
        return jsonify(
            result="steins",
            message="D-MAIL 穿过了 Kerr 黑洞。变动率突破收束 —— 世界, 被改变了。\n"
                    "Reading Steiner: 你的记忆没有丢失。\n"
                    "椎名真由理: 平安无事。牧濑红莉栖: 平安无事。第三次世界大战: 不会发生。",
            divergence=STEINS, flag=FLAG)

    return jsonify(result="converged",
                   message="D-MAIL 被收束力场吞噬了。变动率发生微幅变动, 随即回到 %s。\n"
                           "(签名验证失败 —— 你用的密钥不是 2010 世界线的那个。"
                           "IBN5100 会记得一切。)" % ALPHA)


@app.errorhandler(404)
def not_found(e):
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><title>404</title></head>
<body style="background:#050805;color:#39ff14;font-family:monospace">
<h1>404 — 世界线变动</h1>
<p>这条世界线上不存在该页面。Reading Steiner 告诉我, 它在另一条世界线上。</p>
<p><small>EL PSY KONGROO</small></p></body></html>""", 404


if __name__ == "__main__":
    bind = os.environ.get("HTTP_BIND", "127.0.0.1")   # 仅监听本地, 由研究所网关对外
    port = int(os.environ.get("HTTP_PORT", "8000"))
    print("=" * 60)
    print(" 未来道具研究所 — 主控台 v2.1")
    print(" HTTP  %s:%d   MQTT: %s:%d (daru / SuperHaker2010)"
          % (bind, port, MQTT_HOST, MQTT_PORT))
    print(" 初始世界线: %s (α)   →  目标: %s (Steins;Gate)" % (ALPHA, STEINS))
    print(" EL PSY KONGROO.")
    print("=" * 60)
    threading.Thread(target=mqtt_setup, daemon=True).start()
    app.run(host=bind, port=port, threaded=True)
