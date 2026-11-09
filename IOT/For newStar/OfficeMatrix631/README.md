# OfficeMatrix 631

IoT / 网络打印服务练习题。建议放在进阶练习或决赛体验区；不建议作为新生入门必做题。

* **题目名称：** OfficeMatrix 631
* **题目类型：** MISC（IoT / 网络打印设备）
* **题目难度：** 困难（适合 NewStar 后段 / 决赛体验 / 赛后教学）
* **出题人：** a1ester
* **考点：**
  1. IPP 打印协议交互与设备能力发现（匿名获取 PPD 驱动描述文件）
  2. 作业属性 → 内部选项串的序列化与信任边界跨越（换行注入，真实 CVE-2026-34980 路径）
  3. CUPS 过滤链与调度器 backchannel 控制记录（`PPD:` 前缀）的利用
  4. 渲染结果回收（作业名取件码）
* **描述：** 见 [player/README.md](player/README.md)（题面，放题时直接使用）
* **flag：** 动态（GZCTF 通过 `GZCTF_FLAG` 注入）
* **Writeup：** 完整题解由出题人私有维护，赛后公开简版另行提供。

## 交付结构

- `build/`：单个 GZCTF 动态容器镜像的构建上下文。含上游 CUPS 2.4.16 源码包及 SHA-256 校验；2.4.17 包只用于出题人对照构建。
- `player/`：给选手的题面；`printer_service_manual.txt` 可在放题后作为分级提示附件。
- `organizer/`：保留在出题人本地私有工作区，不随内部共享仓库提交。
- `submit/`：GitHub 提交包（上面三者的独立拷贝 + 提交流程说明），提交时以它为准。
- `playtest/`：盲测材料（临时，测试结束可整个删除）。

## GZCTF 部署

在 `build/` 中构建 `linux/amd64` 镜像并上传到赛题平台使用的私有镜像仓库：

```bash
docker build --platform linux/amd64 -t officematrix631:gzctf build
```

平台题型选 **动态容器**，镜像使用上面构建的标签，容器端口填 **8888/tcp**，每队独立实例。平台将动态 flag 放在 `GZCTF_FLAG` 环境变量中；启动脚本将原值写入容器内 `/run/ctf/flag`，之后不再把它传给子进程。兼容仅提供 `FLAG` 的本地运行环境。缺少两者时启动失败。无需 Compose、Secret 挂载、宿主机卷或固定宿主机端口。Dockerfile 不写 `EXPOSE`，由平台映射容器端口。

当前平台镜像：`115.231.235.113:40001/xswctf2026/officematrix631:latest`。

IPP 和预览共用平台下发的同一个主机与端口：

```text
ipp://HOST:PORT/printers/OfficeMatrix
http://HOST:PORT/preview/<取件码>
```

仅作本地冒烟测试时：

```bash
docker run --rm --name officematrix-local \
  -e GZCTF_FLAG='flag{local_test_only}' \
  -p 127.0.0.1:18888:8888 officematrix631:gzctf
python3 organizer/solve.py 127.0.0.1 18888
```

比赛环境不要把本地测试 flag 用作有效 flag。运行时建议限制 CPU、内存、进程数；容器不要挂载 Docker socket、宿主机目录或额外权限。此题运行真实的旧版 CUPS，必须每队一容器，并只通过平台公开 8888/tcp。`POST /reset` 会清空当前容器的作业和输出，供该队恢复被错误 payload 损坏的队列。

## 出题定位

选手要从 IPP 属性、CUPS 选项串与过滤器状态消息之间找出跨信任边界的换行注入，然后让设备自检组件把动态令牌打印出来。题面提供打印机模型、公开 PPD、作业名取件规则；不提供源码、CVE 编号或解题 payload。设备对外不暴露 CUPS 版本指纹（Web UI 与 IPP `cups-version` 均显示为 2.4.99）。参考解需自行做 IPP 请求编码；分级提示可附最小 IPP 模板，把机械编码成本降为工具使用，考点聚焦在信任边界。

质量评估与验证状态由出题人私有维护。
