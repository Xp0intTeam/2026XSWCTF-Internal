# AsciiFastjson2 构建

## 构建镜像

```bash
./build.sh
```

等价于在 `app/` 下执行 `mvn package`，再执行 `docker compose build`。`app/Dockerfile` 会复制
`target/ascii-fastjson-0.0.1.jar`，所以必须先完成 Maven 构建。

## 启动与停止

```bash
GZCTF_FLAG='flag{test}' docker compose up -d   # 入口 http://localhost:1313
docker compose down
```

`docker-compose.yml` 要求 `GZCTF_FLAG`，缺失时 compose 会直接报错。
