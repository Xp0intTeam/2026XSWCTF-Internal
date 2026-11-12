# xornote

* **题目名称：** xornote

* **题目类型：** PWN

* **题目难度：** 困难

* **出题人：** CVZRun

* **考点：**
1. glibc 2.39 tcache 机制：safe-linking、`tcache_key`、以及 **2.34+ 必须投毒表头**（`counts[tc_idx] > 0` 才会走 tcache）

2. 块内元数据的三段自定义加密（`tag` / `handler` / `cookie`）逆向

3. UAF → 泄漏 → tcache 投毒 → 重叠改写 → 劫持 `handler` 回调拿 RCE
* **描述：** 
  
  一个 glibc 2.39 的笔记程序。里面似乎藏了个大的？

* **解题路径：** 
  
  1. 利用程序留存的free(15)泄露 `g_nonce` 
  
  2. 通过已知 `g_nonce` , `tag` 和 `handler` ，可以得到所有块对应的 `session` 
  
  3. 通过 `UAF` ，利用 unosorted_bin ，得到 libc 基地址
  
  4. `tcache_poisioning` 投毒，伪造 `handler` 为 system，data 填 /bin/sh，利用show_note函数拿到shell
- **其他：**
  
  镜像命名: `115.231.235.113:40001/xswctf2026/xornote:v1` 
  
  暴露端口:7000
