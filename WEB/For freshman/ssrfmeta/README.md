# LinkShot

* **题目名称：** LinkShot

* **题目类型：** WEB

* **题目难度：** 容易

* **出题人：** godown

* **分值：** 800pt

* **考点：**

1. SSRF —— "导入外链"功能直接抓取用户提供的 URL
2. 云元数据 —— 从 `169.254.169.254` 拿到实例角色的临时 AK/SK
3. 凭据利用 —— 用 AK/SK 调用 STS 换取短期票据
4. 对象存储 —— 用票据读取私有对象里的 flag

* **描述：**

LinkShot 是一个"导入外链"的小服务，部署在一台云主机上。

* **flag：** 动态 FLAG（GZCTF `GZCTF_FLAG`，模板 `XSWCTF{[GUID]}`）

* **Writeup：** 见下方。

---

## 思路

LinkShot 的业务是"导入外链"：抓取用户给的 URL，把内容写入对象存储，再返回一个可访问的 OSS 地址。

拿到题目后先看首页。页面很干净，只有标题、实例地址和一个输入框。

![首页](img/01-home.png)

随便提交一个 URL，服务会把内容抓回来，返回一个 JSON，里面是一个 `/oss/files/...` 的地址。这说明两件事：服务端会替我们发起请求（SSRF 入口），而且这台机器上有一个对象存储服务。

题目描述提到这是一台云主机。云主机 + SSRF，第一反应就是实例元数据服务：

```text
http://169.254.169.254/
```

这是各大云厂商通用的元数据地址（AWS、阿里云、腾讯云等都使用 `169.254.169.254`，部分厂商还有自己的变体）。元数据里有实例 ID、用户数据，以及最关键的——绑定的 IAM 角色临时凭据。

---

## 解题过程

### 1. 列角色

把元数据地址填进输入框，LinkShot 会抓取它并导入对象存储，返回一个 OSS 地址：

![页面里的结果](img/02-preview.png)

打开返回的 OSS 地址，才是真正的内容：

![角色列表](img/03-role.png)

直接请求接口也可以，只是要多走一步——先拿到 `object` 字段，再访问它：

```text
/api/preview?url=http://169.254.169.254/latest/meta-data/iam/security-credentials/
```

URL 里的 `:`、`/`、`?` 需要编码后放进外层参数，否则会被外层查询串的解析截断。

返回 `ctf-role`，说明这台实例绑定了一个名为 `ctf-role` 的角色。

### 2. 取临时凭据

把角色名拼到路径后面，用同样的方式导入：

```text
/api/preview?url=http://169.254.169.254/latest/meta-data/iam/security-credentials/ctf-role
```

打开返回的 OSS 地址：

![临时凭据](img/04-creds.png)

得到 JSON，里面有 `AccessKeyId`、`SecretAccessKey`、`Token`，以及一个自定义字段 `ServiceEndpoints`——它直接给出了 `/sts` 和 `/oss` 两个代理路径。到这里，SSRF 已经完成了它的使命：拿到了云账号的临时身份。

### 3. 用 AK/SK 换票据

STS 入口是 `http://<TARGET>/sts`。真实云里这一步是 `AssumeRole`：用长期或临时凭据换一个权限更小、有效期更短的会话票据。

这里用浏览器演示——本地页面从元数据取到 AK/SK，把它们放进 POST 请求体，再把请求体和响应都渲染出来：

![STS 换票](img/05-sts.png)

请求体里能直接看到 `accessKeyId` 和 `secretAccessKey`，STS 就是用这对凭据换票的。

返回：

```json
{
  "ticket": "eyJzY29wZSI6ImZsYWciLCJleHAiOjE3OTM5NjM0NTF9.lpOHy1Xl99ZitfnT8mECszrVIndSu7O92zt6FulHx9g",
  "expiresAt": 1793963451
}
```

票据 5 分钟有效，scope 固定为 `flag`。

> 截图里的 STS 页面是本地辅助页，只用于在 Chrome 里完成一次 JSON POST 并截图；真实解题时用 `curl` 即可。STS 只接受 POST，而 SSRF 只能发 GET，所以这一步必须拿 AK/SK 到自己机器上做，不能靠 SSRF 代劳。

### 4. 用票据取 flag

对象存储入口是 `http://<TARGET>/oss`。访问根路径可以看到对象列表，`flag` 标记为 private：

```text
http://<TARGET>/oss/
```

访问 `/flag` 时需要带上票据（`X-Ticket` 头或 `ticket` 查询参数都可以）：

```text
http://<TARGET>/oss/flag?ticket=<ticket>
```

![flag](img/06-flag.png)

拿到（下图为本地测试时的示例，比赛实例为动态 flag）：

```text
flag{c8def05e567b70305aa35c814742f81b}
```

---

## 关键点

1. **业务功能就是 SSRF 入口**：一个"导入外链"的预览功能就够了，不需要多复杂的参数。
2. **OSS 地址是自然线索**：应用本来就把抓取结果写进对象存储，返回的地址直接暴露了 OSS 的存在；但 flag 在私有对象里，必须换票才能读。
3. **元数据路径是固定结构**：`/latest/meta-data/iam/security-credentials/` 先列角色，再拼角色名取凭据。
4. **URL 编码**：内层 URL 作为外层查询参数的值，必须整段编码，否则 `&`、`#` 等字符会破坏请求。
5. **SSRF 的能力边界**：只能发 GET，打不到 STS 的 POST；STS 这一步必须把凭据拿出来用。
6. **票据有作用域和有效期**：scope 限定为 `flag`，过期时间 5 分钟，拿到票据要尽快用。
