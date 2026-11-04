* **题目名称：** 星辰社区

* **题目类型：** WEB

* **题目难度：** 中等

* **出题人：** a1wAys

* **考点：**

1. 逻辑漏洞 —— 资源去重逻辑把权限列一起复制了
2. 路径穿越 + 上传校验绕过 —— 模板文件名可控、`include` 不要求 `.php`
3. PHP 引擎内存破坏 —— 绕过 `disable_functions` / `open_basedir`

* **描述：**

一个 PHP 写的论坛站，表面上似乎没什么问题。

flag 在服务器的 `/flag` 里，站内任何页面都不显示。

* **flag：** 动态 FLAG。GZCTF 注入 `GZCTF_FLAG` 环境变量，`docker-entrypoint.sh`
在启动时把它写进 `/flag` 并从进程环境里抹掉。

* **Writeup：** 见下方「三段链条」

---

## 附件

`player/Community.zip` —— 完整源码（题目定位为**源码审计 + 引擎利用**），
解压后是 `build/` 一棵树，可以直接 `docker compose up --build` 起本地环境。

## 三段链条

### 一、头像去重 → 提权

`build/src/app/assets.php` 里，上传头像走 `asset_register()`：
内容摘要相同的资源不重复落盘，直接把库里那条记录返回。

`asset_lookup_by_hash()` 为了「复用的时候一并还原上传者的个人资料」，
`LEFT JOIN` 了上传者所在的 `users` 行 —— `isadmin` 跟着一起被捞出来。
返回的这条记录可能属于**别人**，而 `asset_sync_profile()` 会把记录里
「`users` 表也有的列」全部合并过去，`$protected` 里没有 `isadmin`。

于是：下载管理员的头像 → 原样重新上传 → 自己的 `isadmin` 变成 1。
提示语和普通上传完全一样，没有差分反馈。

### 二、后台模板路径穿越 → PHP 执行

`build/src/app/bootstrap.php` 的 `render_notice()` 按管理员填的模板名
`include` 文件。名字经过 `template_path()`，里面有个 `str_replace('../', '', $name)`，
用 `....//` 即可绕过（替换一次后剩 `../`）。

上传侧只校验 `getimagesize()`，它只看文件头 —— 造一个 GIF + PHP 的 polyglot
当头像传上去，落成 `public/uploads/avatars/<md5>.gif`（md5 在设置页可见）。
模板名填 `....//public/uploads/avatars/<md5>.gif` → `include` → 代码执行。

### 三、unserialize UAF → 读 /flag

防线是 `disable_functions`（命令执行 + 一批文件读取函数全禁）
加上 `open_basedir = /var/www/html:/tmp`，`ffi.enable = 0`。

两层互补：`include` 是语言结构，`disable_functions` 管不到，但 `open_basedir` 挡着；
反过来 `open_basedir` 管不到 `system()` 拉起的子进程。

出路是 PHP `Serializable` 的 var_hash UAF：`zend_user_unserialize()` 漏了
`BG(serialize_lock)++`，递归 `unserialize()` 会共用外层 var_hash，撑爆属性表
即可制造悬空引用。再顺着 `standard` 模块的静态 `zend_function_entry[]`
把 `zif_system` 的真身挖出来 —— `disable_functions` 只改了运行时的
`function_table`，模块 `.data.rel.ro` 里那份没动。

拿到命令执行后 `cat /flag`。

## 构建

```bash
cd build
FLAG='flag{test}' docker compose up --build -d
# http://127.0.0.1:8080
# admin 密码在 docker compose logs web 里
```

平台部署参数：

| 项 | 值 |
|---|---|
| 镜像 | `115.231.235.113:40001/xswctf2026/community:latest` |
| 服务端口 | `80` |
| 动态 flag | 开启 |

## 注意

- **基础镜像锁了 digest，别随手改。** 第三段的内存偏移（`ft_off=+0x1c8`、`delta=0xe0`）
  绑在 `libphp.so` 的链接布局上，换 PHP 版本或换构建方式会**静默失效** —— 不报错，只是打不通
- 上传目录只能下载、不能执行脚本，且上传扩展名由 MIME 白名单钉死（png/jpg/gif/webp）。
  **这条被改坏的话第二段会直接失效**
- `app/` 和 `templates/` 不能对外可访问，DocumentRoot 必须指向 `public/`
