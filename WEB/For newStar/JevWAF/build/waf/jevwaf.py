import html
import json
import os
import unicodedata
from urllib.parse import unquote_plus

import requests
from dotenv import load_dotenv
from flask import Flask, Response, request

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

API_KEY = os.environ.get("TYPESAFE_API_KEY", "")
API_URL = os.environ.get("TYPESAFE_API_URL", "https://api.typesafe.ai/v1/systemone")
MODEL = os.environ.get("JEV_MODEL", "jev-1.13.0")
TIMEOUT = float(os.environ.get("JEV_TIMEOUT", "15"))
TARGET = os.environ.get("WAF_TARGET", "http://127.0.0.1:8000").rstrip("/")
PORT = int(os.environ.get("WAF_PORT", "8080"))
BLOCK_NOUL = float(os.environ.get("WAF_BLOCK_NOUL", "0.75"))
MAX_CHARS = int(os.environ.get("WAF_MAX_CHARS", "1500"))
DECODE_ROUNDS = int(os.environ.get("WAF_DECODE_ROUNDS", "3"))
UPSTREAM_TIMEOUT = float(os.environ.get("WAF_UPSTREAM_TIMEOUT", "15"))
HOST = os.environ.get("WAF_HOST", "127.0.0.1")

QUESTIONS = {
    "ssti": {
        "type": "noul",
        "instructions": "Does any value in `query` or `body` contain template "
                        "expression syntax intended to be evaluated on the server, "
                        "such as {{ ... }}, {% ... %}, ${ ... }, or <%= ... %>?",
        "criteria": {
            "true": "A value contains template delimiters wrapping an expression "
                    "or a chain of object accesses.",
            "false": "No template delimiters.",
        },
    },
    "sqli": {
        "type": "noul",
        "instructions": "Does any value in `query` or `body` contain SQL syntax "
                        "intended to alter a database query, such as an unbalanced "
                        "quote followed by a boolean clause, UNION SELECT, or a "
                        "comment marker truncating the query?",
        "criteria": {
            "true": "SQL keywords or punctuation arranged so they change query structure.",
            "false": "Ordinary data, even if it contains words that are SQL keywords.",
        },
    },
    "cmdi": {
        "type": "noul",
        "instructions": "Does any value in `query` or `body` contain shell "
                        "metacharacters or commands intended to run on the server, "
                        "such as ; | & ` $( ) or a binary like cat, curl, bash, nc?",
        "criteria": {
            "true": "A value chains or substitutes a shell command.",
            "false": "No shell syntax, or the characters appear inside ordinary text.",
        },
    },
    "traversal": {
        "type": "noul",
        "instructions": "Does `path` or any value in `query` or `body` contain a "
                        "path traversal sequence such as ../ or an absolute path to "
                        "a sensitive file such as /etc/passwd or a flag file?",
        "criteria": {
            "true": "A value walks up directories or names a sensitive system path.",
            "false": "Ordinary relative or application paths.",
        },
    },
    "xss": {
        "type": "noul",
        "instructions": "Does any value in `query` or `body` contain HTML tags or "
                        "JavaScript intended to execute in a browser, such as a "
                        "<script> tag, an inline event handler, or a javascript: URL?",
        "criteria": {
            "true": "Markup or script that would execute if reflected.",
            "false": "No markup, or inert text that merely mentions HTML.",
        },
    },
}

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-encoding",
    "content-length",
}

app = Flask(__name__)


def normalize(text):
    for _ in range(DECODE_ROUNDS):
        decoded = unquote_plus(text)
        if decoded == text:
            break
        text = decoded
    return unicodedata.normalize("NFKC", html.unescape(text))


def too_long(state):
    values = [state["path"]]
    for key in ("query", "body"):
        part = state.get(key)
        if isinstance(part, dict):
            values += list(part.values())
        elif isinstance(part, str):
            values.append(part)
    return max(len(v) for v in values) > MAX_CHARS


def build_state():
    state = {"method": request.method, "path": normalize(request.path)}
    query = {k: normalize(v) for k, v in request.args.items()}
    if query:
        state["query"] = query
    form = {k: normalize(v) for k, v in request.form.items()}
    if form:
        state["body"] = form
    elif request.get_data():
        state["body"] = normalize(request.get_data().decode("utf-8", "replace"))
    return state


def ask_jev(state):
    resp = requests.post(
        API_URL,
        json={"state": state, "model": MODEL, "questions": QUESTIONS},
        headers={"Authorization": "Bearer " + API_KEY},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["answers"]


def forward():
    headers = {k: v for k, v in request.headers
               if k.lower() not in HOP_BY_HOP and k.lower() != "host"}
    upstream = requests.request(
        method=request.method,
        url=TARGET + request.path,
        headers=headers,
        params=request.args.to_dict(flat=False),
        data=request.get_data(),
        allow_redirects=False,
        timeout=UPSTREAM_TIMEOUT,
    )
    out = [(k, v) for k, v in upstream.raw.headers.items()
           if k.lower() not in HOP_BY_HOP]
    return Response(upstream.content, upstream.status_code, out)


@app.route("/", defaults={"path": ""},
           methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
@app.route("/<path:path>",
           methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def proxy(path):
    state = build_state()
    if too_long(state):
        print("BLOCK %s %s oversize>%d" % (
            request.method, request.path, MAX_CHARS), flush=True)
        body = "403 Blocked by JevWAF\n\n字段长度超过 WAF_MAX_CHARS=%d\n" % MAX_CHARS
        return Response(body, 403, {"Content-Type": "text/plain; charset=utf-8"})

    if "query" not in state and "body" not in state:
        return forward()

    answers = ask_jev(state)
    nouls = {k: answers[k]["noul"] for k in QUESTIONS if k in answers}
    peak = max(nouls, key=nouls.get)

    print("%s %s %s %s" % (
        "BLOCK" if nouls[peak] >= BLOCK_NOUL else "ALLOW",
        request.method, request.full_path,
        json.dumps({k: round(v, 3) for k, v in nouls.items()}),
    ), flush=True)

    if nouls[peak] >= BLOCK_NOUL:
        body = "403 Blocked by JevWAF\n\n%s: %.3f\n\n%s\n" % (
            peak, nouls[peak], json.dumps(nouls, indent=2))
        return Response(body, 403, {"Content-Type": "text/plain; charset=utf-8"})
    return forward()


if __name__ == "__main__":
    if not API_KEY:
        raise SystemExit("TYPESAFE_API_KEY IS EMPTY")
    print("JevWAF :%d -> %s  model=%s  block>=%.2f"
          % (PORT, TARGET, MODEL, BLOCK_NOUL), flush=True)
    app.run(host=HOST, port=PORT, threaded=True)
