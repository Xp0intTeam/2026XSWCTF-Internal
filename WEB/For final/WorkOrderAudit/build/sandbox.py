"""受限邮件模板沙箱。

本模块只做一件事：把纯文本里的 ``{{ root.field }}`` 占位符替换成白名单标量值。

硬性约束（有意为之）：

* 不使用 ``jinja2`` / ``eval`` / ``exec`` / ``getattr`` / ``str.format``；
* 静态校验与运行时解析共用同一套「表达式白名单」，静态拦截与运行时兜底都不是装饰；
* 沙箱只负责「能不能访问」，不负责「该不该出现在这个作用域」——上下文投影由调用方决定。

因此本模块可以脱离整站独立跑用例：

    >>> validate_template("工单 #{{ ticket.id }}")
    []
    >>> render_template_safe("工单 #{{ ticket.id }}", {"ticket": {"id": 7}})
    ('工单 #7', ['ticket.id'])
"""

from __future__ import annotations

import re

MAX_TEMPLATE_BYTES = 4096
MAX_RENDER_BYTES = 8192

ALLOWED_ROOTS = ("ticket", "operator")

_PATH_RE = re.compile(r"^(?:ticket|operator)\.[a-z][a-z0-9_]*$")
_ROOT_RE = re.compile(r"^(?:ticket|operator)$")
_CONTROL_RE = re.compile(
    r"\b(?:if|else|elif|endif|for|endfor|while|endwhile|block|endblock|macro|endmacro"
    r"|set|with|endwith|include|extends|import|from|raw|endraw|filter|endfilter"
    r"|call|endcall|autoescape|do|trans)\b",
    re.IGNORECASE,
)
_OPERATOR_CHARS_RE = re.compile(r"[+\-*/%=<>!&^~,;:\[\]{}'\"@#\\`$?]")
_WHITESPACE_RE = re.compile(r"\s")


def _placeholder_hint(root: str) -> str:
    return "不允许整体输出根对象：`" + root + "`。请写出具体字段，例如 {{ " + root + ".name }}。"


def _check_expression(expr: str) -> list[str]:
    """检查单个 ``{{ ... }}`` 内部表达式，返回可读错误列表（空列表表示合规）。"""
    if not expr:
        return ["占位符内容为空：请写成 {{ ticket.id }} 这样的两段式字段路径。"]

    if "{" in expr or "}" in expr:
        return ["占位符内出现嵌套花括号：`" + expr + "`，模板只支持单层 {{ ... }} 变量替换。"]

    if "|" in expr:
        return ["不允许使用管道或过滤器：`" + expr + "`。"]

    if "(" in expr or ")" in expr:
        return ["不允许方法调用或带括号的表达式：`" + expr + "`。"]

    if _CONTROL_RE.search(expr):
        return ["不允许控制流语句（if / for / set / macro 等）：`" + expr + "`。"]

    if "__" in expr:
        return ["禁止访问下划线开头或 dunder 属性：`" + expr + "`。"]

    if _OPERATOR_CHARS_RE.search(expr):
        return ["不允许出现运算符、字面量或分隔符：`" + expr + "`，只支持「根对象.字段」取值。"]

    if _WHITESPACE_RE.search(expr):
        return ["字段路径中不允许空白字符：`" + expr + "`。"]

    if expr.startswith(".") or expr.endswith(".") or ".." in expr:
        return ["字段路径格式不合法：`" + expr + "`。"]

    if _ROOT_RE.match(expr):
        return [_placeholder_hint(expr)]

    if _PATH_RE.match(expr):
        return []

    if "." not in expr:
        return ["`" + expr + "` 不是合法字段路径：根对象只能是 ticket 或 operator。"]

    root, field = expr.split(".", 1)
    if root not in ALLOWED_ROOTS:
        return ["不允许的根对象 `" + root + "`：只允许 ticket 或 operator。"]
    if not field or field.startswith("_"):
        return ["禁止下划线开头的属性名：`" + expr + "`。"]
    if "." in field:
        return ["只支持两段式路径（根对象.字段），不支持多级属性：`" + expr + "`。"]
    return ["字段名不合法：`" + expr + "`。字段名必须小写字母开头，只含小写字母、数字与下划线。"]


def _scan(source: str) -> tuple[list[str], list[str]]:
    """扫描模板，返回 (所有表达式, 结构性错误)。"""
    expressions: list[str] = []
    errors: list[str] = []
    index = 0
    length = len(source)
    while index < length:
        start = source.find("{{", index)
        stray = source.find("}}", index)
        if start < 0:
            if stray >= 0:
                errors.append("第 %d 个字符处出现多余的 `}}`：占位符必须成对出现。" % (stray + 1))
            break
        if 0 <= stray < start:
            errors.append("第 %d 个字符处出现多余的 `}}`：占位符必须成对出现。" % (stray + 1))
            index = stray + 2
            continue
        end = source.find("}}", start + 2)
        if end < 0:
            errors.append("第 %d 个字符处起的占位符缺少闭合的 `}}`。" % (start + 1))
            break
        expressions.append(source[start + 2:end].strip())
        index = end + 2
    return expressions, errors


def validate_template(source: str) -> list[str]:
    """静态语法校验，返回逐项可读中文错误；空列表表示通过。"""
    if not isinstance(source, str):
        return ["模板源码必须是文本。"]

    errors: list[str] = []
    size = len(source.encode("utf-8"))
    if size > MAX_TEMPLATE_BYTES:
        errors.append(
            "模板长度超限：当前 %d 字节，上限 %d 字节。" % (size, MAX_TEMPLATE_BYTES)
        )

    if "{%" in source or "%}" in source:
        errors.append("不支持 {% ... %} 模板标签：本引擎只支持 {{ 路径 }} 变量替换。")

    expressions, scan_errors = _scan(source)
    errors.extend(scan_errors)

    seen: set[str] = set()
    for expr in expressions:
        for message in _check_expression(expr):
            if message not in seen:
                seen.add(message)
                errors.append(message)
    return errors


def _resolve(expr: str, context: dict) -> str:
    """把单个表达式解析成字符串：非法表达式与缺失键一律渲染为空。"""
    if _check_expression(expr):
        return ""
    root, field = expr.split(".", 1)
    bucket = context.get(root)
    if not isinstance(bucket, dict):
        return ""
    value = bucket.get(field, "")
    if isinstance(value, bool):
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def _truncate(text: str) -> str:
    payload = text.encode("utf-8")
    if len(payload) <= MAX_RENDER_BYTES:
        return text
    return payload[:MAX_RENDER_BYTES].decode("utf-8", "ignore")


def render_template_safe(
    source: str, context: dict[str, dict[str, str | int]]
) -> tuple[str, list[str]]:
    """受限渲染。

    返回 ``(rendered_text, sorted_context_keys)``；``sorted_context_keys`` 只含键名
    （形如 ``ticket.id``），供渲染记录保存「仅有键名、不含值」的快照。
    """
    if not isinstance(source, str):
        source = ""
    if not isinstance(context, dict):
        context = {}

    keys: set[str] = set()
    for root, bucket in context.items():
        if isinstance(bucket, dict):
            for field in bucket:
                keys.add("%s.%s" % (root, field))
    sorted_keys = sorted(keys)

    pieces: list[str] = []
    index = 0
    length = len(source)
    while index < length:
        start = source.find("{{", index)
        if start < 0:
            pieces.append(source[index:])
            break
        pieces.append(source[index:start])
        end = source.find("}}", start + 2)
        if end < 0:
            # 未闭合的占位符：丢弃其后内容，不抛异常、不泄露对象 repr。
            break
        pieces.append(_resolve(source[start + 2:end].strip(), context))
        index = end + 2

    return _truncate("".join(pieces)), sorted_keys
