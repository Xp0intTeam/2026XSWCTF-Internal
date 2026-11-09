# AsciiFastjson2

* **题目名称：** AsciiFastjson2

* **题目类型：** WEB

* **题目难度：** 困难

* **出题人：** godown

* **分值：** 1300pt

* **考点：**

1. GBK 脏写入 —— 报告只收 ASCII、按 GBK 落盘，非 ASCII 字节会被改写
2. ascii-jar —— 受限 DEFLATE + padding，生成只含允许 ASCII 字节的 JAR
3. fastjson2 默认配置 —— `checkAutoType` 的 FNV 哈希白名单分支，无需开启 autoType
4. 类加载 —— `LaunchedURLClassLoader` 把 `jar:file:` 类型还原成路径并加载本地 JAR
5. 外带 —— 恶意类静态块读 `/flag` 并主动回连

* **描述：**

报告服务：纯文本报告按 GBK 写入本地报告目录；`/api/load` 用 fastjson2 默认配置按 JSON 描述重新加载报告。目标：读取 `/flag`。

* **flag：** 动态 FLAG（GZCTF `GZCTF_FLAG`，模板 `XSWCTF{[GUID]}`）

* **Writeup：** 见下方。

---

## 思路

![UI](img/ui.png)

白盒能看到：

1. `/api/report` 只接受纯 ASCII，按 **GBK** 写入 `/tmp/reports/<id>`；
2. `/api/load` 接收用户 JSON，先无 autoType 解析、递归校验所有 `@type`，只允许
   `jar:file:` 类型并禁止 `http:`/`https:`；
3. 解析线程的 TCCL 切到 `LaunchedURLClassLoader`；
4. 另有 `/api/unlock` 用于解除一次性锁。

![源码](img/00-source.png)

关键点：

- 普通 JAR 的字节 ≥0x80 会被 GBK 改写，必须用 ascii-jar；
- fastjson2 默认不开 `SupportAutoType`，但 `checkAutoType` 有 FNV 哈希白名单分支；
- 默认 accept 哈希是 `FNV("com.alibaba.fastjson.util.AntiCollisionHashMap") = 0xa8aaa929446ffce4`；
- 需要 z3 解一个 FNV 碰撞后缀，并把它放在**路径 id** 里；
- `LaunchedURLClassLoader` 会把点号还原成斜杠，并把整个 `jar:file:/...!/Evil` 当类名，class 内部名要改成完整 URL。

## 步骤

### 1. 解 FNV 后缀

```bash
python tools/solve_suffix.py a4
```

5 个 CJK 字符，使
`FNV("jar:file:.tmp.reports.a4" + suffix + "!.Evil")` 命中 `0xa8aaa929446ffce4`。

完整 id = `a4` + suffix。

![FNV 碰撞](img/01-fnv.png)

### 2. 生成 ascii-jar

- 编译 `Evil`（静态块读 `/flag` 并回连监听器）；
- 把 class 内部名改成完整 `jar:file:/tmp/reports/<full-id>!/Evil`；
- 受限 DEFLATE 压缩 + padding，使 CRC/长度/偏移都在允许 ASCII 集合；
- 单条目 JAR，entry 为 `Evil.class`。

![生成 payload](img/02-payload.png)

### 3. 写入与触发

```bash
python solve.py --host host.docker.internal --port 4444
```

- `/api/report` 把 JAR 文本按 GBK 写入 `/tmp/reports/<full-id>`；
- `/api/load` 构造 `@type` `jar:file:.tmp.reports.<full-id>!.Evil`；
- fastjson2 默认解析 → FNV 命中默认 accept 哈希 → `loadClass` → `LaunchedURLClassLoader` 从本地报告目录读 JAR → 类名与完整 URL 匹配 → 静态块执行；
- 读 `/flag`，回连监听器。

![写入报告](img/03-report.png)

![触发加载](img/04-load.png)

![外带 flag](img/05-flag.png)

### 4. 重复测试

```bash
curl -X POST http://localhost:1313/api/unlock
python solve.py --id a5 --host host.docker.internal --port 4444
```

解锁只重置 `LOCKED`；JVM 已加载的类不会卸载，所以要换新 id 或重新生成 payload。

这里恶意类可以打外带，也可以打内存马，看你们 ai 水平了。本意是想外带的，这样至少 AI 不能梭哈，但是打内存马也是认可了。
