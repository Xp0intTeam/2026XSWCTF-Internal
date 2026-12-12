* **题目名称：** GhostWorker

* **题目类型：** MISC

* **题目难度：** 中等（Medium）

* **出题人：** 夏饭orz

* **AI Policy：** A1 受限

* **考点：**

1. 内存镜像中的进程伪装识别（COMM 与 ARGS 都伪装成内核线程，真线程挂在 PID 2 下，它却挂在 init 下）
2. `memfd` 匿名可执行映射的定位与转储（磁盘上已无此文件），静态分析还原密钥派生算法
3. 进程堆结构体定位（固定魔数 + 定长布局），按字段恢复派生素材
4. 已删除但仍被持有的文件 → 页缓存 inode 页恢复 → AES-256-GCM 解密，并排除演练对照样本

> 说明：以上是设计上的取证链（也是推荐路径）。内存里的 `GWVAULT1` 结构和 `GWAUDIT1` 密文都是明文魔数，直接扫描整份镜像也能定位结构体与密文并完成解密——这条路同样要还原派生算法，只是跳过了 vol 插件步骤。

* **描述：**

值班室空调坏掉的那个凌晨，`audit-relay-04` 非常懂事地安静了下来：没有报警，没有错误码，只有那份季度审计归档在几秒钟内完成了它职业生涯的最后一次自我了断。交班的同学说没事，清理脚本都跑完了；旁边的同学说不对，`ps` 里干干净净，可他就是觉得有什么东西还在喘气 —— 而且那玩意儿的名字，鬼才信它是内核线程。趁它还没凉透，我们把这台机器的整条命都拔下来做成了内存镜像：日志是干净的，磁盘上什么都没剩，真正记仇的只有内存。找回被吞掉的归档，然后告诉我们它锁着的是什么。

* **flag：** 静态 FLAG，见 `build/platform-flag.txt`（`flag{9a4e7c1b3d8f2056e4a1c9b7f3028d6e}`）

* **Writeup：** 见下方。

---

## 附件与重建

下发材料为 `player/题面.md` 与附件 `player/ghost-worker.zip`（含 `memory.raw`、`symbols/linux-<kernel>.json.xz`、`incident.txt`）。整个构建与验证链路都跑在独立镜像 `ghostworker-builder:latest` 内（内含同版本内核、ISF 符号表、`musl-gcc`、`busybox`、`qemu-system-x86_64`、`volatility3` 与 `cryptography`）：

```powershell
docker build -t ghostworker-builder:latest .\build -f .\build\Dockerfile.builder
docker run --rm -v "${PWD}:/work" -w /work ghostworker-builder:latest python3 build/generate.py
docker run --rm -v "${PWD}:/work" -w /work ghostworker-builder:latest python3 build/verify.py
```

`generate.py` 只把密文与派生素材送进虚拟机（明文 Flag 永不进入客户机内存），随后经 QEMU Monitor 采集物理内存并打包；`verify.py` 用真实 `vol` 走完整取证链路做验收。中间产物与串口日志保留在 `build/_stage/`（可随时删除重建）。

验收基线是 `volatility3 2.28.2`（`pip install volatility3` 的当前版本；环境准备不计入难度）。更老的 2.11.x 上 `linux.pstree` 会因 `pslist` 字段数变化报 `TypeError`、`pagecache.InodePages --dump` 需要额外给输出文件名、`linux.lsof` 对已删文件不显示 `(deleted)`；遇到这类输出差异先升级 vol，不要当成题目问题。

客户机内的角色字样已中性化：init 只传 `a` / `b`，文件名是 `v-a.cfg` / `a-a.enc`（`b` 同理），memfd 名是 `gw-engine-a` / `gw-engine-b`；`vault-target` / `audit-archive` 这类角色文件名在镜像里为 0 次。两个伪装名由 worker 二进制按角色选择，运行时通过 argv0 写成 `[kworker/u4:1]` / `syslog-relay`，不再由 init 脚本直接写出。

## Writeup

### 1. 找出那个“内核线程”

`incident.txt` 说明现场有常驻进程在清理后仍然活着。用 `linux.pstree` / `linux.psaux` 看进程树：真内核线程的 COMM 和 ARGS 都是 `kworker/u4:1` 这种形式，伪装进程一模一样；区别只在父进程——真线程挂在 PID 2（`kthreadd`）下，它却挂在 init（PID 1）下，而且没有对应的真实服务。

### 2. 拿回“磁盘上不存在”的可执行体

对目标 PID 跑 `linux.proc.Maps --pid <PID> --dump`：除 `[heap]` 等常规项外，可见 `/memfd:gw-engine-a (deleted)` 的 4 段可执行/只读/数据映射（`0x400000`~`0x407000`）—— 程序被 loader 用 `memfd_create` + `fexecve` 拉起后就删掉了磁盘副本，只活在内存里。反编译导出的 `.text`/`.rodata` 段（或按虚拟地址拼回加载映像），可见结构体魔数 `GWVAULT1` 与 SHA-256 密钥派生逻辑：

```
key = SHA256( (seed XOR mask) || session_id )
```

`seed`/`mask` 是 32 字节，`session_id` 是 16 字节 ASCII。

### 3. 从堆里取派生素材

再 dump 同一进程的 `[heap]`，按 `GWVAULT1` 找 128 字节的 `vault_ctx`：`0x20 session_id[16]`、`0x30 seed[32]`、`0x50 mask[32]`（`0x74` 的滚动校验与 `0x78` 的 8 字节封印可以自检，顺便确认没解析错）。按上式异或 + 哈希即得 32 字节 AES-256-GCM 密钥。

### 4. 恢复被删掉的密文并解密

`linux.lsof` 里目标进程还挂着一个 `(deleted)` 的 `/tmp/a-a.enc` fd —— 文件被 `unlink` 了但 fd 还在，inode 与页缓存都留在内存中。用 `vol -f memory.raw -s symbols -o out linux.pagecache.InodePages --find /tmp/a-a.enc --dump` 恢复密文，格式为 52 字节头（`GWAUDIT1` + 版本 + 密文长度 + `session_id` + 12 字节 nonce）后接密文与 16 字节 tag，用第 3 步的密钥做 AES-256-GCM（无 AAD）解密即得 Flag。旁边的 `syslog-relay` 是演练对照进程，同样手法解出来只是一条“这是演练、没有 Flag”的提示。
