* **题目名称：** 工单审核系统（WorkOrderAudit）

* **题目类型：** WEB

* **题目难度：** 简单（Normal）

* **出题人：** 夏饭orz

* **AI Policy：** A0 禁止

* **考点：**

1. 认证与发信通道归属校验缺失（`account` 与 `notify_mailbox` 被当作彼此独立的输入，票据按账号签发、投递按邮箱执行）
2. 模板来源路径拼接缺陷与数据外带（`os.path.join` 被绝对路径整体替换，工单通知正文读取任意文件并寄回申请人收件箱）

* **描述：**

某公司采购部的工单审核系统：申请人自助注册后可提交采购工单，后台每 20 秒自动审批一次，并把审批结果以站内通知邮件投递到申请人的 `@mail.local` 收件箱。值班人员维护全站唯一的通知模板，还可以额外指定一个「模板来源」文件作为工单通知正文。平台不连外部 SMTP，Flag 由平台写入容器 `/flag.txt`，站点任何页面都不会展示它。请从公开的业务页面出发，把 Flag 取出来。

* **flag：** 动态 FLAG（GZCTF `GZCTF_FLAG`，写入容器 `/flag.txt`）

* **Writeup：** 见下方。

---

## 部署与启动

单队独立动态容器部署（不可多队共享实例），容器端口 `8000`，健康检查 `GET /healthz`。

```bash
cd build && GZCTF_FLAG='flag{workorder_local_only}' docker compose up -d
```

手工等价方式：

```bash
docker build -t xswctf-final-workorder-audit ./build
docker run --rm -p 127.0.0.1:8000:8000 -e 'GZCTF_FLAG=flag{workorder_local_only}' xswctf-final-workorder-audit
```

## Writeup

### 1. 密码找回越权接管 Staff

1. 注册一名申请人（如 `alice`），得到已登记的站内地址 `alice@mail.local`。
2. 登录后打开 `/reset`，可见输入只有「要重置的账号」；抓包能看到请求体同时带 `account` 与隐藏字段 `notify_mailbox=alice@mail.local`。把 `account` 改成业务说明页公开的值班账号 `staff_notify`，`notify_mailbox` 保持自己的地址，提交。
3. 服务端只校验投递地址是系统内已登记邮箱，未校验它属于该账号——票据按 `account` 签发、投递按 `notify_mailbox` 执行。
4. 收件箱拿到 `/reset/<token>` 链接（15 分钟有效、单次使用），设置新口令后用 `staff_notify` 登录，导航出现「模板管理」。

### 2. 模板来源绝对路径读取 Flag

1. `staff_notify` 进 `/staff/templates`，页面下半部分的「模板来源」写明：设置后工单通知邮件的正文改为读取该文件内容。保存侧只拦路径里的 `..`，读取侧用 `os.path.join(TEMPLATE_DIR, raw)` 拼接。
2. 填 `/flag.txt` 保存成功——绝对路径把基准目录整体替换掉，页面只回显读取到的路径与字节数，不回显内容。
3. 切回自己的申请人账号（`Staff` 提交工单会 403），在 `/tickets` 提交一张工单，金额 ≤ 5000 分即被批准。
4. 等一轮 20 秒审批周期，收件箱收到触发路径为「工单通知」的邮件，正文即 Flag 文件内容。

### 一键脚本

```bash
python exp/exp.py --base-url http://127.0.0.1:8000 --path /flag.txt
# 可选：对运行中的实例跑非预期解探针
python exp/probe_unintended.py --base-url http://127.0.0.1:8000 --db /data/app.db
```
