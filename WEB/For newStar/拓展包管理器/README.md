* **题目名称：** Python 扩展包管理器

* **题目类型：** WEB

* **题目难度：** 中等

* **出题人：** fearless123

* **考点：**

1. 目录扫描
2. Jinja2 沙箱 SSTI
3. JWT 伪造
4. .pth 劫持 RCE

* **描述：**

一个公司内部的扩展包管理平台,支持上传扩展包描述文件并热加载

* **flag：** 动态FLAG

* **Writeup：**

首页 `Set-Cookie` 下发 user JWT(httponly=False,可直接读);目录扫描发现隐藏的 `/board` 留言板，把 `config` 作为传入对象可以直接 `{{config}}` 获取整个字典,泄露 `JWT_SECRET`:

```
{{config}}
```

用泄露的 secret 伪造 admin JWT(HS256),带上 `Authorization: Bearer` 调上传接口与 reload 接口。上传任意后缀文件不受限制,写 `evil.pth` 到 packages 目录:

```
import os; os.system('mkdir static;env>static/1.html')
```

`POST /packages/reload` 触发 `site.addsitedir` 扫描目录并执行 .pth 中以 `import` 开头的行,随后访问static/1.html获取回显。

