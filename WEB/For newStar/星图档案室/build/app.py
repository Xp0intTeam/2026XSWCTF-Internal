from __future__ import annotations

import copy
import math
import os
import re
from pathlib import Path

from flask import Flask, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from jinja2 import Environment, StrictUndefined, TemplateSyntaxError

DEFAULT_TEMPLATE = """{{ show }} · 观测简报
记录人：{{ observer }}

本次记录 {{ stars | length }} 颗恒星。
{% for star in stars %}
{{ star['name'] }} / {{ star['id'] }}
   {{ star['note'] }}
{% endfor %}
观测结束，交接下一班。
"""

MAX_TEMPLATE_BYTES = 16 * 1024
MAX_OUTPUT_BYTES = 64 * 1024
MAX_REQUEST_BYTES = 128 * 1024

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    SEND_FILE_MAX_AGE_DEFAULT=0,
)

FLAG_PATH = os.environ.get("STAR_ARCHIVE_FLAG_PATH", "/flag")
REQUIRE_FLAG = os.environ.get("STAR_ARCHIVE_REQUIRE_FLAG", "0") == "1"

CATALOG = {
    "show": "秋季星表",
    "observer": "夜班技术员 07",
    "stars": [
        {
            "id": "VEGA-01",
            "name": "织女一",
            "ra": "18h36m56.3s",
            "dec": "+38°47′01″",
            "mag": "0.03",
            "note": "夏季大三角顶点，用于穹顶校准。",
        },
        {
            "id": "SIRIUS-01",
            "name": "天狼星",
            "ra": "06h45m08.9s",
            "dec": "-16°42′58″",
            "mag": "-1.46",
            "note": "全天最亮恒星。",
        },
        {
            "id": "POLARIS-01",
            "name": "勾陈一",
            "ra": "02h31m49.1s",
            "dec": "+89°15′51″",
            "mag": "1.98",
            "note": "北极星，用于方位校准。",
        },
    ],
}

RA_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*h\s*(\d+(?:\.\d+)?)\s*m\s*(\d+(?:\.\d+)?)\s*s\s*$",
    re.IGNORECASE,
)
DEC_RE = re.compile(
    r"^\s*([+-])?\s*(\d+(?:\.\d+)?)\s*°\s*(\d+(?:\.\d+)?)\s*[′']\s*(\d+(?:\.\d+)?)\s*[″\"]\s*$"
)


def dome_xy(ra_text: str, dec_text: str) -> tuple[float, float]:
    ra_match = RA_RE.match(ra_text or "")
    dec_match = DEC_RE.match(dec_text or "")
    if not ra_match or not dec_match:
        return 200.0, 200.0

    hours, minutes, seconds = (float(value) for value in ra_match.groups())
    ra_degrees = (hours + minutes / 60.0 + seconds / 3600.0) * 15.0

    sign, degrees, arc_minutes, arc_seconds = dec_match.groups()
    dec_degrees = float(degrees) + float(arc_minutes) / 60.0 + float(arc_seconds) / 3600.0
    if sign == "-":
        dec_degrees = -dec_degrees
    dec_degrees = max(-90.0, min(90.0, dec_degrees))

    radius = 170.0 * (90.0 - dec_degrees) / 180.0
    angle = math.radians(ra_degrees % 360.0)
    x = 200.0 + radius * math.sin(angle)
    y = 200.0 - radius * math.cos(angle)
    return round(x, 1), round(y, 1)


def catalog_context() -> dict:
    catalog = copy.deepcopy(CATALOG)
    for star in catalog["stars"]:
        star["x"], star["y"] = dome_xy(star["ra"], star["dec"])
    catalog["count"] = len(catalog["stars"])
    return catalog


class ReportError(ValueError):
    """A generic, user-facing report error."""


class RequestTooLarge(Exception):
    """The submitted template is above the configured limit."""


def render_report(source: str, context: dict) -> str:
    if "." in source or "_" in source:
        raise ReportError("报告模板包含违禁字符。")

    environment = Environment(
        autoescape=False,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )

    chunks = []
    size = 0
    for chunk in environment.from_string(source).generate(**context):
        size += len(chunk.encode("utf-8"))
        if size > MAX_OUTPUT_BYTES:
            raise ReportError("报告内容过长，请精简模板后重试。")
        chunks.append(chunk)
    return "".join(chunks)


def template_preflight() -> None:
    try:
        if render_report("{{ 7 * 7 }}", {}) != "49":
            raise RuntimeError("report preflight failed")
    except Exception as exc:
        raise RuntimeError("report preflight failed") from exc


def bootstrap_flag() -> None:
    """Write the platform-provided GZ_FLAG to the challenge file once."""
    value = os.environ.pop("GZ_FLAG", None)
    if value is None:
        return
    path = Path(FLAG_PATH)
    path.write_text(value, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def flag_preflight() -> None:
    try:
        readable = os.access(FLAG_PATH, os.R_OK) and os.path.getsize(FLAG_PATH) > 0
    except OSError:
        readable = False
    if readable:
        return
    if REQUIRE_FLAG:
        raise RuntimeError("challenge file is not readable")
    app.logger.warning("challenge file is not available; local development only")


def read_template() -> str:
    upload = request.files.get("file")
    if upload is not None and upload.filename:
        raw = upload.stream.read(MAX_TEMPLATE_BYTES + 1)
        if len(raw) > MAX_TEMPLATE_BYTES:
            raise RequestTooLarge()
        try:
            source = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ReportError("请上传 UTF-8 编码的文本模板。") from None
    elif request.mimetype == "text/plain":
        raw = request.stream.read(MAX_TEMPLATE_BYTES + 1)
        if len(raw) > MAX_TEMPLATE_BYTES:
            raise RequestTooLarge()
        try:
            source = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ReportError("请使用 UTF-8 编码的文本模板。") from None
    else:
        source = request.form.get("template", "")
        if len(source.encode("utf-8")) > MAX_TEMPLATE_BYTES:
            raise RequestTooLarge()

    if not source.strip():
        raise ReportError("请先编写报告模板或选择文件。")
    return source


@app.after_request
def response_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def workspace(source: str, report: str | None, error: str | None):
    return render_template(
        "index.html",
        template_text=source,
        preview=catalog_context(),
        report_text=report,
        error=error,
    )


@app.get("/")
def index():
    return workspace(
        DEFAULT_TEMPLATE,
        render_report(DEFAULT_TEMPLATE, catalog_context()),
        None,
    )


@app.post("/report/preview")
def preview():
    source = DEFAULT_TEMPLATE
    try:
        source = read_template()
        report = render_report(source, catalog_context())
    except (RequestTooLarge, RequestEntityTooLarge):
        return too_large(None)
    except TemplateSyntaxError as exc:
        return workspace(source, None, f"报告生成失败（第 {exc.lineno} 行）。"), 400
    except ReportError as exc:
        return workspace(source, None, str(exc)), 400
    except Exception:
        return workspace(source, None, "报告生成失败，请检查模板内容。"), 400

    return workspace(source, report, None)


@app.errorhandler(413)
def too_large(_error):
    return render_template(
        "error.html",
        title="请求过大",
        message="模板上限为 16 KB。",
    ), 413


@app.errorhandler(404)
def not_found(_error):
    return render_template(
        "error.html",
        title="页面不存在",
        message="这个地址没有可用的页面。",
    ), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return render_template(
        "error.html",
        title="请从工作台预览",
        message="编写报告模板后，点击预览报告。",
    ), 405


@app.errorhandler(500)
def server_error(_error):
    return render_template(
        "error.html",
        title="处理失败",
        message="请稍后重试。",
    ), 500


bootstrap_flag()
template_preflight()
flag_preflight()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=False)
