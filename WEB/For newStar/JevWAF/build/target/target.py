import os

from flask import Flask, render_template_string, request

app = Flask(__name__)

PORT = int(os.environ.get("TARGET_PORT", "8000"))
HOST = os.environ.get("TARGET_HOST", "127.0.0.1")

PAGE = """<!doctype html>
<html lang="zh">
<head>
  <meta charset="utf-8">
  <title>Greeting Card Studio</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f1117; color: #e6e6e6;
           display: flex; min-height: 100vh; align-items: center; justify-content: center; }
    .wrap { width: min(560px, 90vw); }
    .card { background: #171a23; border: 1px solid #262b38; border-radius: 12px;
            padding: 1.75rem; margin-bottom: 1.5rem; }
    input { width: 100%; box-sizing: border-box; padding: .6rem .75rem; font-size: 1rem;
            background: #0f1117; color: #e6e6e6; border: 1px solid #2f3546;
            border-radius: 8px; margin-bottom: .75rem; }
    button { padding: .55rem 1.1rem; background: #3d5afe; color: #fff; border: 0;
             border-radius: 8px; cursor: pointer; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Greeting Card Studio</h1>
    <div class="card">__CARD__</div>
    <form method="get" action="/card">
      <input name="name" placeholder="收件人姓名">
      <button type="submit">生成贺卡</button>
    </form>
  </div>
</body>
</html>"""


@app.get("/")
def index():
    return render_template_string(PAGE.replace("__CARD__", "填入收件人姓名即可生成贺卡"))


@app.get("/card")
def card():
    name = request.args.get("name", "friend")
    return render_template_string(
        PAGE.replace("__CARD__", "<h2>Hello, " + name + "!</h2>"))


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, threaded=True)
