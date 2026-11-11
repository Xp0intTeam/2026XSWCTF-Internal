# pwn_docker (GZCTF confine)

## 1. Build

1. `src/pwn`: 服务端二进制；`src/start.sh`: 按仓库模板保留的启动脚本（本基础镜像实际入口是 `/init.sh`，见 Run）。
2. `lib/libc.so.6`、`lib/ld-linux-x86-64.so.2`: 出题使用的 glibc 2.39-0ubuntu8.9；Dockerfile 第一阶段（`ubuntu:24.04` builder）从 `lib/` 拷入，第二阶段从 builder 拷进 chroot，保证与 `../player/libc.so.6` 的偏移一致。
3. `stackkkk.c`: 源码，仅存档。
4. `Dockerfile`: `FROM ubuntu:24.04 AS builder` + `ghcr.io/gzctf/challenge-base/confine:alpine`，参考 PWN 新版模板。
5. 用 GZCTF 平台构建/部署；本地可以 `docker build -t pwn_si .`（Docker 镜像名必须小写）。

玩家附件：`../player/` 下只有 `pwn` 和 `libc.so.6`。

## 2. Run & Stop

- GZCTF confine 基础镜像的 `/init.sh` 会自动把 `GZCTF_FLAG` 写入 `/home/ctf/flag`，以 ctf 用户执行 `socat TCP-LISTEN:7000,... /chroot /home/ctf /pwn`。`src/start.sh` 按模板保留；平台若以它作为入口，同样监听 7000。
- 本地示例：`docker run --rm -p 7000:7000 -e GZCTF_FLAG='XSWCTF{...}' pwn_si`，然后 `nc 127.0.0.1 7000`。
