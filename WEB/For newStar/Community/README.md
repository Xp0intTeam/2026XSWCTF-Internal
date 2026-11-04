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


* **flag：** 动态 FLAG。


## 附件

`player/Community.zip` —— 完整源码（题目定位为**源码审计 + 引擎利用**），
解压后是 `build/` 一棵树，可以直接 `docker compose up --build` 起本地环境。

