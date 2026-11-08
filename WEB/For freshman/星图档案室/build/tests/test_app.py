import io
import os
import re
import shutil
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

import pytest

from app import DEFAULT_TEMPLATE, MAX_TEMPLATE_BYTES, app, catalog_context, render_report


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with app.test_client() as client:
        yield client


def submit(client, template):
    return client.post("/report/preview", data={"template": template})


def report(response):
    match = re.search(
        r'<pre class="report-output"[^>]*>(.*?)</pre>',
        response.get_data(as_text=True),
        re.S,
    )
    return unescape(match.group(1)) if match else None


def read_payload(path: Path) -> str:
    fixed = (
        r'{{ cycler|attr("\x5f\x5finit\x5f\x5f")|attr("\x5f\x5fglobals\x5f\x5f")'
        r'|attr("\x5f\x5fgetitem\x5f\x5f")("\x5f\x5fbuiltins\x5f\x5f")'
        r'|attr("\x5f\x5fgetitem\x5f\x5f")("open")('
    )
    return fixed + repr(str(path)) + r', encoding="utf-8")|attr("read")() }}'


def temporary_directory() -> Path:
    base = Path(tempfile.gettempdir()) / "starprobe" / uuid.uuid4().hex
    base.mkdir(parents=True)
    return base


def test_default_page_is_a_working_report(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "秋季星表 · 观测简报" in report(response)
    assert all(name in report(response) for name in ("织女一", "天狼星", "勾陈一"))
    assert "{{ show }}" in response.get_data(as_text=True)
    assert 'name="template"' in response.get_data(as_text=True)


def test_expression_and_business_context(client):
    response = submit(client, "{{ 7 * 7 }} | {{ show }} | {{ stars|length }}")
    assert response.status_code == 200
    assert report(response) == "49 | 秋季星表 | 3"


def test_loops_and_unicode(client):
    response = submit(
        client,
        "{% for star in stars %}{{ star['name'] }}\n{% endfor %}",
    )
    assert response.status_code == 200
    assert report(response) == "织女一\n天狼星\n勾陈一\n"


def test_dot_and_underscore_filters(client):
    for source in ("{{ show.name }}", "{{ missing_variable }}"):
        response = submit(client, source)
        text = response.get_data(as_text=True)
        assert response.status_code == 400
        assert "包含违禁字符" in text
        assert "Traceback" not in text


def test_filtered_payload_has_no_filtered_chars():
    root = temporary_directory()
    try:
        path = root / "flag"
        path.write_text("flag{filter_probe}", encoding="utf-8")
        payload = read_payload(path)
        assert "." not in payload
        assert "_" not in payload
        assert "." not in DEFAULT_TEMPLATE
        assert "_" not in DEFAULT_TEMPLATE
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_file_read_has_real_contents_and_preserves_special_characters(client):
    root = temporary_directory()
    try:
        target = root / "flag"
        expected = "flag{ssti_local_read}\n<&>\n第二行\n"
        target.write_text(expected, encoding="utf-8")
        response = submit(client, read_payload(target))
        assert response.status_code == 200
        assert report(response) == expected
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_upload_takes_priority_and_reads_file(client):
    root = temporary_directory()
    try:
        target = root / "flag"
        target.write_text("flag{upload_ssti}", encoding="utf-8")
        response = client.post(
            "/report/preview",
            data={
                "template": "ignored",
                "file": (io.BytesIO(read_payload(target).encode("utf-8")), "report.j2"),
            },
        )
        assert response.status_code == 200
        assert report(response) == "flag{upload_ssti}"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_upload_bom_and_plain_text_body(client):
    response = client.post(
        "/report/preview",
        data={"file": (io.BytesIO(b"\xef\xbb\xbf{{ 6 * 7 }}"), "report.txt")},
    )
    assert report(response) == "42"

    response = client.post(
        "/report/preview",
        data="{{ observer }}".encode(),
        content_type="text/plain",
    )
    assert report(response) == "夜班技术员 07"


def test_invalid_upload_has_generic_error(client):
    response = client.post(
        "/report/preview",
        data={"file": (io.BytesIO(b"\xff\xfe"), "report.j2")},
    )
    assert response.status_code == 400
    assert "UTF-8" in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "source",
    ["{{", "{{ missingvariable }}", "{{ 1 / 0 }}"],
)
def test_template_errors_are_generic_and_retain_source(client, source):
    response = submit(client, source)
    text = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "报告生成失败" in text
    assert "Traceback" not in text
    assert "ZeroDivisionError" not in text
    assert "UndefinedError" not in text
    assert "report-output" not in text
    assert "report-empty" in text


def test_empty_source(client):
    response = submit(client, "  ")
    assert response.status_code == 400
    assert "请先编写报告模板" in response.get_data(as_text=True)


def test_output_escaped_even_with_safe_filter(client):
    source = '{{ "<script>alert(1)</script>" | safe }}'
    response = submit(client, source)
    assert report(response) == "<script>alert(1)</script>"
    assert "<script>alert(1)</script>" not in response.get_data(as_text=True)


def test_generated_template_syntax_is_not_evaluated_twice(client):
    response = submit(client, '{{ "{{ 7 * 7 }}" }}')
    assert report(response) == "{{ 7 * 7 }}"


def test_template_and_request_size_limits(client):
    assert submit(client, "x" * (MAX_TEMPLATE_BYTES + 1)).status_code == 413
    assert client.post(
        "/report/preview",
        data={"file": (io.BytesIO(b"x" * (MAX_TEMPLATE_BYTES + 1)), "large.txt")},
    ).status_code == 413
    assert client.post(
        "/report/preview",
        data=b"x" * (129 * 1024),
        content_type="text/plain",
    ).status_code == 413


def test_output_limit(client):
    response = submit(client, '{{ "x" * 70000 }}')
    assert response.status_code == 400
    assert "报告内容过长" in response.get_data(as_text=True)


def test_no_shared_state_between_reports(client):
    response = submit(client, "{{ stars|attr('clear')() }}")
    assert response.status_code == 200
    assert report(client.get("/")).count("VEGA-01") == 1
    assert len(catalog_context()["stars"]) == 3
    assert render_report("{{ 7 * 7 }}", {}) == "49"


def test_concurrent_file_reads_do_not_mix_contexts(client):
    root = temporary_directory()
    try:
        paths = [root / f"probe{i}" for i in range(8)]
        for index, path in enumerate(paths):
            path.write_text(f"isolated-{index}", encoding="utf-8")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(
                    lambda path: render_report(read_payload(path), catalog_context()),
                    paths,
                )
            )
        assert results == [f"isolated-{i}" for i in range(8)]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_old_xml_route_and_source_paths_unavailable(client):
    for path in (
        "/catalog/preview",
        "/help",
        "/catalogs/legacy.xml",
        "/flag",
        "/app.py",
        "/DESIGN.md",
        "/README.md",
    ):
        assert client.get(path).status_code == 404
    assert client.post("/catalog/preview", data={"xml": "<catalog/>"}).status_code == 404
    assert client.get("/report/preview").status_code == 405


def test_public_resources_have_no_solution_terms(client):
    paths = (
        "/",
        "/static/style.css",
        "/static/workspace.js",
        "/static/mark.svg",
        "/missing",
    )
    terms = (
        "SSTI",
        "XXE",
        "Jinja",
        "lxml",
        "ENTITY",
        "SYSTEM",
        "file://",
        "/flag",
        "flag{",
        "cycler",
        "__globals__",
        "__builtins__",
        "黑名单",
        "漏洞",
        "解题",
    )
    for path in paths:
        text = client.get(path).get_data(as_text=True)
        for term in terms:
            assert term not in text, (path, term)
    assert "XML" not in client.get("/").get_data(as_text=True)


def test_headers(client):
    for response in (
        client.get("/"),
        submit(client, "{{ 7 * 7 }}"),
        submit(client, "{{"),
    ):
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_missing_production_file_blocks_startup(monkeypatch, tmp_path):
    import app as module

    monkeypatch.setattr(module, "FLAG_PATH", str(tmp_path / "missing"))
    monkeypatch.setattr(module, "REQUIRE_FLAG", True)
    with pytest.raises(RuntimeError, match="not readable"):
        module.flag_preflight()


def test_gz_flag_bootstrap(monkeypatch, tmp_path):
    import app as module

    target = tmp_path / "flag"
    monkeypatch.setenv("GZ_FLAG", "flag{env_injected}")
    monkeypatch.setattr(module, "FLAG_PATH", str(target))
    module.bootstrap_flag()
    assert target.read_text(encoding="utf-8") == "flag{env_injected}"
    assert "GZ_FLAG" not in os.environ
