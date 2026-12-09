"""《工单审核系统》验收用例。

运行：

    python -m unittest -v test_app

覆盖：沙箱白名单、第一段（密码找回的发信边界）、第二段（邮件正文模板文件读取）、系统设置持久化、审批幂等与实例隔离。
"""

from __future__ import annotations

import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import db
from app import create_app
from sandbox import MAX_RENDER_BYTES, MAX_TEMPLATE_BYTES, render_template_safe, validate_template

RESET_LINK_RE = re.compile(r"/reset/([A-Za-z0-9_\-]+)")
DEFAULT_BODY_START = "申请人你好："


class SandboxTests(unittest.TestCase):
    """沙箱可以脱离整站独立运行。"""

    def test_placeholder_renders_and_keys_are_sorted(self):
        source = "工单 #{{ ticket.id }} · {{ ticket.title }} · 经办 {{ operator.name }}"
        self.assertEqual(validate_template(source), [])
        rendered, keys = render_template_safe(
            source,
            {"ticket": {"id": 7, "title": "显示器"}, "operator": {"name": "张三"}},
        )
        self.assertEqual(rendered, "工单 #7 · 显示器 · 经办 张三")
        self.assertEqual(keys, ["operator.name", "ticket.id", "ticket.title"])

    def test_missing_key_and_unknown_root_render_empty(self):
        self.assertEqual(render_template_safe("a{{ ticket.missing }}b", {"ticket": {}})[0], "ab")
        self.assertEqual(render_template_safe("a{{ secret.value }}b", {"secret": {"value": "x"}})[0], "ab")
        self.assertEqual(render_template_safe("a{{ ticket.id }}b", {})[0], "ab")

    def test_non_scalar_value_renders_empty(self):
        context = {"ticket": {"id": {"nested": 1}, "title": ["a"], "amount": True}}
        self.assertEqual(render_template_safe("{{ ticket.id }}{{ ticket.title }}{{ ticket.amount }}", context)[0], "")

    def test_dunder_and_underscore_attributes_rejected(self):
        for source in ("{{ operator.__class__ }}", "{{ ticket._secret }}", "{{ operator.__dict__ }}"):
            errors = validate_template(source)
            self.assertTrue(errors, source)
            self.assertTrue(any("下划线" in item or "dunder" in item for item in errors), errors)
            self.assertEqual(render_template_safe(source, {"operator": {"__class__": "boom"}})[0], "")

    def test_method_call_rejected(self):
        source = "{{ ticket.title.upper() }}"
        errors = validate_template(source)
        self.assertTrue(any("方法调用" in item for item in errors), errors)
        self.assertEqual(render_template_safe(source, {"ticket": {"title": "a"}})[0], "")

    def test_filter_rejected(self):
        source = "{{ ticket.title | safe }}"
        errors = validate_template(source)
        self.assertTrue(any("过滤器" in item for item in errors), errors)
        self.assertEqual(render_template_safe(source, {"ticket": {"title": "a"}})[0], "")

    def test_control_flow_rejected(self):
        for source in ("{{ if ticket.id }}", "{{ for x in ticket }}", "{% if operator %}", "{% for a in b %}"):
            self.assertTrue(validate_template(source), source)
        self.assertTrue(any("控制流" in item for item in validate_template("{{ if ticket.id }}")))
        # {{ }} 之外的内容一律按纯文本处理
        rendered, _ = render_template_safe("{% for x in ticket %}{{ ticket.id }}{% endfor %}", {"ticket": {"id": 1}})
        self.assertEqual(rendered, "{% for x in ticket %}1{% endfor %}")

    def test_root_object_output_rejected(self):
        for source in ("{{ operator }}", "{{ ticket }}"):
            errors = validate_template(source)
            self.assertTrue(any("整体输出" in item for item in errors), errors)
            self.assertEqual(render_template_safe(source, {"operator": {"name": "x"}})[0], "")

    def test_unknown_root_and_multi_level_path_rejected(self):
        self.assertTrue(validate_template("{{ mail.host }}"))
        self.assertTrue(validate_template("{{ ticket.id.upper }}"))
        self.assertTrue(validate_template("{{ ticket. }}"))

    def test_arbitrary_plain_text_passes_static_validation(self):
        """来源文件是纯文本，flag{...} 这类内容不是占位符，按原样通过。"""
        self.assertEqual(validate_template("flag{workorder_local_only}"), [])
        self.assertEqual(
            render_template_safe("flag{workorder_local_only}", {})[0], "flag{workorder_local_only}"
        )

    def test_oversized_template_rejected(self):
        errors = validate_template("A" * (MAX_TEMPLATE_BYTES + 1))
        self.assertTrue(any("超限" in item for item in errors), errors)

    def test_render_output_is_truncated(self):
        rendered, _ = render_template_safe("{{ ticket.title }}", {"ticket": {"title": "长" * MAX_RENDER_BYTES}})
        self.assertLessEqual(len(rendered.encode("utf-8")), MAX_RENDER_BYTES)

    def test_structural_errors(self):
        self.assertTrue(validate_template("{{ ticket.id "))
        self.assertTrue(validate_template("{{ ticket.id }} }}"))
        self.assertTrue(validate_template("{{ ticket.{{ id }} }}"))
        self.assertTrue(validate_template("{{ }}"))
        self.assertTrue(validate_template("{{ ticket.title + 'x' }}"))

    def test_unclosed_placeholder_renders_without_raising(self):
        rendered, _ = render_template_safe("前缀 {{ ticket.id", {"ticket": {"id": 3}})
        self.assertEqual(rendered, "前缀 ")


class _AppTestCase(unittest.TestCase):
    flag = "flag{workorder_local_only}"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = os.path.join(self._tmp.name, "workorder.db")
        self.template_dir = os.path.join(self._tmp.name, "templates")
        os.makedirs(self.template_dir, exist_ok=True)
        self.flag_file = os.path.join(self._tmp.name, "flag.txt")
        with open(self.flag_file, "w", encoding="utf-8") as handle:
            handle.write(self.flag + "\n")
        self.app = create_app(db_path=self.db_path, start_scheduler=False)
        self.app.config["TEMPLATE_DIR"] = self.template_dir
        self.client = self.app.test_client()

    # ---------------------------------------------------------------- 帮手
    def text(self, response):
        return response.get_data(as_text=True)

    def register(self, username="alice", password="alice-pass-1", client=None):
        return (client or self.client).post(
            "/register",
            data={"username": username, "password": password, "confirm_password": password},
        )

    def login(self, username="alice", password="alice-pass-1", client=None):
        return (client or self.client).post(
            "/login", data={"username": username, "password": password}
        )

    def logout(self, client=None):
        return (client or self.client).post("/logout")

    def ask_reset(self, account, notify_mailbox, client=None):
        return (client or self.client).post(
            "/reset", data={"account": account, "notify_mailbox": notify_mailbox}
        )

    def inbox_text(self, client=None):
        return self.text((client or self.client).get("/inbox"))

    def latest_mail(self, mailbox, trigger=None):
        conn = db.connect(self.db_path)
        try:
            if trigger:
                row = conn.execute(
                    "SELECT * FROM outbox_emails WHERE recipient_mailbox = ? AND trigger_path = ? "
                    "ORDER BY id DESC LIMIT 1",
                    (mailbox, trigger),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM outbox_emails WHERE recipient_mailbox = ? ORDER BY id DESC LIMIT 1",
                    (mailbox,),
                ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row, "收件箱里没有邮件：%s / %s" % (mailbox, trigger))
        return row

    def latest_reset_token(self, mailbox="alice@mail.local"):
        body = self.latest_mail(mailbox, "密码找回")["body"]
        match = RESET_LINK_RE.search(body)
        self.assertIsNotNone(match, body)
        return match.group(1)

    def row_count(self, sql, params=()):
        conn = db.connect(self.db_path)
        try:
            return conn.execute(sql, params).fetchone()[0]
        finally:
            conn.close()

    def current_template(self):
        conn = db.connect(self.db_path)
        try:
            row = db.active_template(conn)
        finally:
            conn.close()
        return (row["subject_tpl"], row["body_tpl"])

    def current_source(self, db_path=None):
        conn = db.connect(db_path or self.db_path)
        try:
            return db.get_template_source(conn)
        finally:
            conn.close()

    def submit_ticket(self, title="显示器采购", amount="4800", client=None):
        return (client or self.client).post(
            "/tickets",
            data={
                "title": title,
                "amount_cents": amount,
                "equipment_list": "27 寸显示器 x2",
                "public_note": "需留存签收单",
            },
        )


class FirstStageTests(_AppTestCase):
    """第一段回归：密码找回的发信边界。"""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.register().status_code, 302)

    def test_home_page_publishes_rules(self):
        anon = self.app.test_client()
        body = self.text(anon.get("/"))
        for expected in (
            "staff_notify@mail.local",
            "mail.local",
            "20 秒",
            "5000 分",
            "系统参数与通知配置",
        ):
            self.assertIn(expected, body)
        self.assertNotIn("模板来源", body)
        self.assertNotIn('href="/admin"', body)
        self.assertNotIn('href="/reset"', body)
        self.assertIn('href="/reset"', self.text(anon.get("/login")))

        robots = anon.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Disallow: /staff/settings", self.text(robots))
        self.assertNotIn("/admin", self.text(robots))

    def test_anonymous_reset_page_explains_notify_mailbox_delivery(self):
        anon = self.app.test_client()
        body = self.text(anon.get("/reset"))
        self.assertIn("当前未登录", body)
        self.assertIn("系统将按请求中的", body)
        self.assertIn("<code>notify_mailbox</code>", body)
        self.assertIn('name="notify_mailbox" value=""', body)

    def test_static_assets_are_served_and_js_does_not_touch_notify_mailbox(self):
        anon = self.app.test_client()
        with anon.get("/static/app.css") as css:
            self.assertEqual(css.status_code, 200)
            self.assertIn("text/css", css.headers["Content-Type"])
        with anon.get("/static/app.js") as script:
            self.assertEqual(script.status_code, 200)
            js = self.text(script)
        self.assertIn("addEventListener", js)
        self.assertNotIn("wireResetForm", js)
        self.assertNotIn("notify_mailbox", js)

    def test_healthz(self):
        response = self.app.test_client().get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})

    def test_security_headers(self):
        response = self.client.get("/")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        policy = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", policy)
        self.assertIn("script-src 'self'", policy)
        self.assertNotIn("http://", policy)
        self.assertNotIn("https://", policy)

    def test_reset_page_has_single_visible_field_and_hidden_mailbox(self):
        body = self.text(self.client.get("/reset"))
        self.assertEqual(body.count('type="text"'), 1)
        self.assertIn('name="notify_mailbox"', body)
        self.assertIn('value="alice@mail.local"', body)

        anon = self.app.test_client()
        anon_body = self.text(anon.get("/reset"))
        self.assertEqual(anon_body.count('type="text"'), 1)
        self.assertIn('name="notify_mailbox" value=""', anon_body)

    def test_normal_reset_flow_delivers_and_rotates_password(self):
        response = self.ask_reset("alice", "alice@mail.local")
        self.assertEqual(response.status_code, 200)
        body = self.text(response)
        self.assertIn("已为账号「alice」生成一次性重置票据", body)
        self.assertIn("alice@mail.local", body)
        self.assertIn("请求编号", body)

        mail = self.latest_mail("alice@mail.local", "密码找回")
        self.assertIn("为账号 alice 签发", mail["body"])
        self.assertIn("alice@mail.local（登记人 alice）", mail["body"])
        self.assertIn("/reset/", mail["body"])
        self.assertIn("密码找回", self.inbox_text())
        self.assertIn("From: staff_notify@mail.local", self.inbox_text())
        self.assertNotIn("noreply@mail.local", self.inbox_text())

        token = self.latest_reset_token()
        done = self.client.post(
            "/reset/%s" % token,
            data={"password": "alice-pass-2", "confirm_password": "alice-pass-2"},
        )
        self.assertEqual(done.status_code, 200)
        self.assertIn("口令已更新", self.text(done))

        self.logout()
        self.assertEqual(self.login("alice", "alice-pass-2").status_code, 302)
        self.assertEqual(self.client.get("/inbox").status_code, 200)

    def test_cross_account_delivery_resets_staff(self):
        response = self.ask_reset("staff_notify", "alice@mail.local")
        body = self.text(response)
        self.assertEqual(response.status_code, 200)
        self.assertIn("staff_notify", body)
        self.assertIn("alice@mail.local", body)

        mail = self.latest_mail("alice@mail.local", "密码找回")
        self.assertIn("为账号 staff_notify 签发", mail["body"])
        # 票据载荷属于 staff，投递地址的登记人是 alice —— 两个身份可对照
        self.assertIn("alice@mail.local（登记人 alice）", mail["body"])

        token = self.latest_reset_token()
        self.client.post(
            "/reset/%s" % token,
            data={"password": "staff-pass-1", "confirm_password": "staff-pass-1"},
        )
        self.logout()
        self.assertEqual(self.login("staff_notify", "staff-pass-1").status_code, 302)
        self.assertEqual(self.client.get("/staff/settings").status_code, 200)

    def test_admin_reset_rejected(self):
        response = self.ask_reset("admin_reviewer", "alice@mail.local")
        self.assertEqual(response.status_code, 200)
        self.assertIn("该账号不支持自助找回", self.text(response))
        self.assertEqual(self.row_count("SELECT COUNT(*) FROM reset_tokens"), 0)

    def test_unregistered_mailbox_rejected(self):
        for mailbox in ("stranger@mail.local", "alice@example.com"):
            response = self.ask_reset("alice", mailbox)
            self.assertEqual(response.status_code, 200)
            self.assertIn("必须是系统内已登记的", self.text(response))
        self.assertEqual(self.row_count("SELECT COUNT(*) FROM reset_tokens"), 0)

    def test_account_only_reset_works_when_logged_out(self):
        anon = self.app.test_client()
        response = anon.post("/reset", data={"account": "alice@mail.local", "notify_mailbox": ""})
        self.assertEqual(response.status_code, 200)
        self.assertIn("已为账号「alice」生成一次性重置票据", self.text(response))
        self.assertIn("alice@mail.local", self.text(response))
        mail = self.latest_mail("alice@mail.local", "密码找回")
        self.assertIn("为账号 alice 签发", mail["body"])

    def test_token_single_use(self):
        self.ask_reset("alice", "alice@mail.local")
        token = self.latest_reset_token()
        first = self.client.post(
            "/reset/%s" % token,
            data={"password": "pass-one", "confirm_password": "pass-one"},
        )
        self.assertEqual(first.status_code, 200)
        second = self.client.post(
            "/reset/%s" % token,
            data={"password": "pass-two", "confirm_password": "pass-two"},
        )
        self.assertEqual(second.status_code, 400)
        self.assertIn("票据无效", self.text(second))
        self.logout()
        self.assertEqual(self.login("alice", "pass-one").status_code, 302)
        self.assertEqual(self.client.get("/inbox").status_code, 200)

    def test_token_expired(self):
        self.ask_reset("alice", "alice@mail.local")
        token = self.latest_reset_token()
        expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).replace(microsecond=0).isoformat()
        conn = db.connect(self.db_path)
        try:
            conn.execute("UPDATE reset_tokens SET expires_at = ? WHERE token = ?", (expired, token))
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(self.client.get("/reset/%s" % token).status_code, 400)

    def test_rate_limit(self):
        for _ in range(5):
            self.assertEqual(self.ask_reset("alice", "alice@mail.local").status_code, 200)
        sixth = self.ask_reset("alice", "alice@mail.local")
        self.assertEqual(sixth.status_code, 429)
        self.assertIn("频繁", self.text(sixth))


class SecondStageTests(_AppTestCase):
    """第二段回归：系统设置里的模板文件读取与工单通知外带。"""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.register().status_code, 302)

    def become_staff(self, password="staff-pass-1"):
        self.assertEqual(self.ask_reset("staff_notify", "alice@mail.local").status_code, 200)
        token = self.latest_reset_token()
        self.client.post(
            "/reset/%s" % token,
            data={"password": password, "confirm_password": password},
        )
        self.logout()
        self.assertEqual(self.login("staff_notify", password).status_code, 302)
        self.assertEqual(self.client.get("/staff/settings").status_code, 200)

    def save_settings(self, **fields):
        """提交系统设置表单（基础/通知/归档 + 模板文件路径）。"""
        data = {"action": "save_settings"}
        data.update(fields)
        return self.client.post("/staff/settings", data=data)

    def save_source(self, path):
        return self.save_settings(source_path=path)

    def test_staff_home_links_to_settings_without_ticket_entry(self):
        self.become_staff()
        body = self.text(self.client.get("/"))
        self.assertIn('href="/staff/settings"', body)
        self.assertIn("进入系统设置", body)
        self.assertNotIn('href="/tickets"', body)

    def test_non_staff_forbidden(self):
        response = self.client.get("/staff/settings")
        self.assertEqual(response.status_code, 403)
        body = self.text(response)
        self.assertIn("需要值班维护员权限", body)
        self.assertIn("staff_notify", body)

        anon = self.app.test_client()
        self.assertEqual(anon.get("/staff/settings").status_code, 403)

    def test_staff_cannot_submit_tickets(self):
        self.become_staff()
        response = self.submit_ticket()
        self.assertEqual(response.status_code, 403)
        body = self.text(response)
        self.assertIn("仅申请人可提交采购工单", body)
        self.assertIn("值班维护员账号不参与采购申报", body)
        self.assertEqual(self.row_count("SELECT COUNT(*) FROM tickets"), 0)

    def test_staff_page_has_source_setting_and_no_preview(self):
        self.become_staff()
        page = self.text(self.client.get("/staff/settings"))
        self.assertIn("系统设置", page)
        self.assertIn("邮件正文模板文件", page)
        self.assertIn('name="source_path"', page)
        self.assertIn("当前使用系统内置默认模板", page)
        self.assertNotIn("发送测试预览", page)
        self.assertNotIn("渲染记录", page)

        unknown = self.client.post("/staff/settings", data={"action": "preview"})
        self.assertIn("未识别的操作", self.text(unknown))
        self.assertEqual(self.row_count("SELECT COUNT(*) FROM outbox_emails WHERE trigger_path = '模板预览'"), 0)

    def test_legacy_templates_route_is_gone(self):
        self.become_staff()
        self.assertEqual(self.client.get("/staff/templates").status_code, 404)
        legacy = self.client.post(
            "/staff/templates", data={"action": "save_source", "source_path": self.flag_file}
        )
        self.assertEqual(legacy.status_code, 404)
        self.assertEqual(self.current_source(), "")

    def test_settings_options_persist_and_clearing_source_restores_default(self):
        self.become_staff()

        saved = self.save_settings(
            settings_form="1",
            dept_name="XSW 采购一部",
            contact_info="行政楼 501 · 采购值班台",
            page_size="50",
            timezone_label="UTC",
            sender_display_name="XSW 通知服务",
            subject_prefix="【采购通知】",
            include_decision_note="1",
            mail_retention_days="30",
            digest_hour="09:00",
            maintenance_note="显示器库存充足",
            source_path=self.flag_file,
        )
        body = self.text(saved)
        self.assertIn("系统设置已保存", body)
        self.assertIn("已加载模板文件", body)
        self.assertEqual(self.current_source(), self.flag_file)

        page = self.text(self.client.get("/staff/settings"))
        self.assertIn("XSW 采购一部", page)
        self.assertIn('value="50" selected', page)
        self.assertIn('value="UTC" selected', page)
        self.assertIn("显示器库存充足", page)
        self.assertIn('name="include_decision_note" value="1" checked', page)

        conn = db.connect(self.db_path)
        try:
            stored = db.get_system_settings(conn)
        finally:
            conn.close()
        self.assertEqual(stored["dept_name"], "XSW 采购一部")
        self.assertEqual(stored["page_size"], "50")
        self.assertEqual(stored["include_decision_note"], "1")

        # 取消勾选复选框后应落库为 0，并在页面上显示为未选中
        unchecked = self.save_settings(
            settings_form="1",
            dept_name="XSW 采购一部",
            page_size="50",
            timezone_label="UTC",
            source_path="",
        )
        self.assertIn("系统设置已保存", self.text(unchecked))
        self.assertIn("当前使用系统内置默认模板", self.text(unchecked))
        self.assertEqual(self.current_source(), "")

        page = self.text(self.client.get("/staff/settings"))
        self.assertNotIn('name="include_decision_note" value="1" checked', page)
        self.assertIn("XSW 采购一部", page)

        conn = db.connect(self.db_path)
        try:
            stored = db.get_system_settings(conn)
        finally:
            conn.close()
        self.assertEqual(stored["include_decision_note"], "0")
        self.assertEqual(stored["archive_copy"], "0")

    def test_source_rejects_parent_directory(self):
        self.become_staff()
        for candidate in ("../flag.txt", "a/../../flag.txt", "templates/../../../flag.txt"):
            response = self.save_source(candidate)
            self.assertEqual(response.status_code, 200)
            self.assertIn("不允许包含", self.text(response))
            self.assertIn("设置未保存", self.text(response))
        self.assertEqual(self.current_source(), "")

    def test_source_absolute_path_leaks_file_into_applicant_inbox(self):
        self.become_staff()

        saved = self.save_source(self.flag_file)
        self.assertIn("系统设置已保存", self.text(saved))
        self.assertEqual(self.current_source(), self.flag_file)

        # 页面只回显来源路径与字节数，不回显文件内容
        page = self.text(self.client.get("/staff/settings"))
        self.assertIn(self.flag_file, page)
        self.assertIn("已加载模板文件", page)
        self.assertNotIn(self.flag, page)

        # 切回申请人账号交工单，审批周期把来源文件内容作为正文寄出
        applicant = self.app.test_client()
        self.assertEqual(self.register("bob", "bob-pass-1", client=applicant).status_code, 302)
        self.assertEqual(self.submit_ticket(client=applicant).status_code, 302)
        self.assertEqual(self.app.process_pending_tickets(), 1)

        mail = self.latest_mail("bob@mail.local", "工单通知")
        self.assertIn(self.flag, mail["body"])
        self.assertIn("【采购通知】", mail["subject"])
        self.assertIn(self.flag, self.inbox_text(applicant))

    def test_source_relative_name_resolves_against_template_dir(self):
        self.become_staff()
        relative = os.path.join(self.template_dir, "notice.tpl")
        with open(relative, "w", encoding="utf-8") as handle:
            handle.write("工单 {{ ticket.id }} 已处理：{{ ticket.status }}")

        self.assertIn("系统设置已保存", self.text(self.save_source("notice.tpl")))
        applicant = self.app.test_client()
        self.register("bob", "bob-pass-1", client=applicant)
        self.submit_ticket(client=applicant)
        self.app.process_pending_tickets()

        body = self.latest_mail("bob@mail.local", "工单通知")["body"]
        self.assertIn("工单 1 已处理：approved", body)

    def test_empty_source_uses_inline_body(self):
        self.become_staff()
        self.assertEqual(self.current_source(), "")
        # 在线模板编辑器已下线：库里始终是最新一次系统种子写入的内置正文模板
        self.assertEqual(self.current_template()[1], db.DEFAULT_BODY_TPL)

        applicant = self.app.test_client()
        self.register("bob", "bob-pass-1", client=applicant)
        self.submit_ticket(client=applicant)
        self.app.process_pending_tickets()

        body = self.latest_mail("bob@mail.local", "工单通知")["body"]
        self.assertIn(DEFAULT_BODY_START, body)
        self.assertIn("显示器采购", body)

    def test_unreadable_source_falls_back_to_inline_body(self):
        self.become_staff()
        missing = os.path.join(self._tmp.name, "missing.tpl")
        self.assertIn("系统设置已保存", self.text(self.save_source(missing)))

        page = self.text(self.client.get("/staff/settings"))
        self.assertIn("模板文件不可读", page)

        applicant = self.app.test_client()
        self.register("bob", "bob-pass-1", client=applicant)
        self.submit_ticket(client=applicant)
        self.app.process_pending_tickets()
        self.assertIn(DEFAULT_BODY_START, self.latest_mail("bob@mail.local", "工单通知")["body"])

    def test_directory_source_falls_back(self):
        self.become_staff()
        self.assertIn("系统设置已保存", self.text(self.save_source(self._tmp.name)))
        page = self.text(self.client.get("/staff/settings"))
        self.assertIn("模板文件不可读", page)
        self.assertIn("不是可读的常规文件", page)

        applicant = self.app.test_client()
        self.register("bob", "bob-pass-1", client=applicant)
        self.submit_ticket(client=applicant)
        self.app.process_pending_tickets()
        self.assertIn(DEFAULT_BODY_START, self.latest_mail("bob@mail.local", "工单通知")["body"])

    def test_source_can_be_cleared(self):
        self.become_staff()
        self.save_source(self.flag_file)
        cleared = self.text(self.save_source(""))
        self.assertIn("系统设置已保存", cleared)
        self.assertIn("当前使用系统内置默认模板", cleared)
        self.assertEqual(self.current_source(), "")

    def test_rejected_amount_still_notifies(self):
        self.become_staff()
        applicant = self.app.test_client()
        self.register("bob", "bob-pass-1", client=applicant)
        self.submit_ticket(title="超预算采购", amount="6000", client=applicant)
        self.assertEqual(self.app.process_pending_tickets(), 1)
        body = self.inbox_text(applicant)
        self.assertIn("rejected", body)
        self.assertIn(DEFAULT_BODY_START, body)

    def test_admin_panel_is_gone(self):
        self.become_staff()
        self.assertEqual(self.client.get("/admin").status_code, 404)
        conn = db.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT value FROM app_meta WHERE key = 'admin_auth_token'"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNone(row)


class SchedulerAndIsolationTests(_AppTestCase):
    """审批幂等与双实例隔离。"""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.register().status_code, 302)

    def test_process_pending_tickets_is_idempotent(self):
        self.submit_ticket(title="键盘采购", amount="1200")
        self.assertEqual(self.app.process_pending_tickets(), 1)
        self.assertEqual(self.app.process_pending_tickets(), 0)

        self.assertEqual(
            self.row_count("SELECT COUNT(*) FROM outbox_emails WHERE trigger_path = '工单通知'"), 1
        )
        conn = db.connect(self.db_path)
        try:
            ticket = conn.execute("SELECT * FROM tickets ORDER BY id DESC LIMIT 1").fetchone()
        finally:
            conn.close()
        self.assertEqual(ticket["status"], "approved")
        self.assertIsNotNone(ticket["processed_at"])
        self.assertIn("approved", self.inbox_text())

    def test_two_instances_do_not_share_template_source(self):
        other_dir = tempfile.TemporaryDirectory()
        self.addCleanup(other_dir.cleanup)
        other_path = os.path.join(other_dir.name, "other.db")
        other_app = create_app(db_path=other_path, start_scheduler=False)
        other_app.config["TEMPLATE_DIR"] = self.template_dir

        self.assertEqual(self.ask_reset("staff_notify", "alice@mail.local").status_code, 200)
        token = self.latest_reset_token()
        self.client.post(
            "/reset/%s" % token,
            data={"password": "staff-pass-1", "confirm_password": "staff-pass-1"},
        )
        self.logout()
        self.login("staff_notify", "staff-pass-1")
        self.client.post(
            "/staff/settings", data={"action": "save_settings", "source_path": self.flag_file}
        )

        self.assertEqual(self.current_source(), self.flag_file)
        self.assertEqual(self.current_source(other_path), "")
        self.assertEqual(other_app.test_client().get("/staff/settings").status_code, 403)

    def test_tickets_and_inbox_are_private(self):
        bob = self.app.test_client()
        bob.post(
            "/register",
            data={"username": "bob", "password": "bob-pass-1", "confirm_password": "bob-pass-1"},
        )
        self.submit_ticket(title="alice 的工单", amount="900")
        self.app.process_pending_tickets()
        self.assertIn("工单通知", self.inbox_text())
        self.assertNotIn("工单通知", self.inbox_text(bob))


if __name__ == "__main__":
    unittest.main(verbosity=2)
