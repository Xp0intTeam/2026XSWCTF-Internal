# ROS2 巡检机器人部署说明

## 构建

当前目录为 Docker 构建上下文，镜像内包含：

- `src/nav_node`：ROS2 导航节点
- `src/proxy.py`：TCP 与 ROS2 之间的桥接器
- `src/start.sh`：每个连接启动导航节点和桥接器
- `src/entrypoint.sh`：写入动态 flag 并启动 `socat`

构建：

```bash
docker build --platform linux/amd64 -t ros2-pwn:v1 .
```

## 本地运行

```bash
docker run --rm -d \
  --name ros2-local \
  -p 19999:9999 \
  -e 'GZCTF_FLAG=flag{local_test_flag}' \
  ros2-pwn:v1
```

容器内服务监听 `0.0.0.0:9999`。本地测试：

```bash
python ../exp.py 127.0.0.1 19999
```

## 平台配置

- 镜像地址：`<registry>/xswctf2026/ros2:v1`
- 容器内端口：`9999`
- 协议：TCP
- 启动命令：使用镜像默认的 `/entrypoint.sh`
- Flag：动态，平台通过 `GZCTF_FLAG` 注入
- 选手附件：仅提供 `player/nav_node`

