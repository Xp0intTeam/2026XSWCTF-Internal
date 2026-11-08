# LinkShot 构建与部署

## 本地 compose 部署

```bash
./deploy.sh --gzctf-flag 'flag{test}'   # 生成随机密钥，构建并启动，入口 http://localhost:8080
./deploy.sh --keep                      # 复用现有 .env 重启
./deploy.sh --down                      # 停止
```

`.env` 里保存 AK/SK、SESSION_TOKEN、TICKET_SECRET、OSS_SERVICE_TOKEN 和 GZCTF_FLAG，不要提交。

## GZCTF 单镜像部署

GZCTF 动态容器只能指定一个镜像，`single/Dockerfile` 把 web、imds、sts、oss 打进同一个容器：

```bash
docker build -f single/Dockerfile -t ssrf-metadata:latest .
docker push <registry>/<repo>:<tag>
```

- 服务端口：`8080`
- 环境变量：平台注入 `GZCTF_FLAG`；缺失时容器不会启动
- 容器内 imds/sts/oss 只监听 `127.0.0.1` 的 `80/8081/8082`，web 在 `/sts/`、`/oss/` 下反代
