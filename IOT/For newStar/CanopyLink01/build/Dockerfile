# CanopyLink 01：温室网关维护口 —— 单镜像 GZCTF 动态容器
#
# 构建:  docker build -t canopylink01 build/
# 本地:  docker run --rm -e GZCTF_FLAG='flag{...}' -p 1502:1502 canopylink01
FROM debian:12-slim

ARG DEBIAN_MIRROR=mirrors.tuna.tsinghua.edu.cn
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN sed -i "s|deb.debian.org|${DEBIAN_MIRROR}|g; s|security.debian.org|${DEBIAN_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends python3 util-linux ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# gateway：服务运行时的非特权用户（uid 1000）
RUN useradd --system --uid 1000 --no-create-home --shell /usr/sbin/nologin gateway \
 && install -d -m 0755 /opt/canopylink \
 && install -d -m 0755 /run/ctf

COPY src/server.py src/canonical.py /opt/canopylink/
COPY entrypoint.sh /usr/local/sbin/entrypoint.sh
COPY healthcheck.py /opt/canopylink/healthcheck.py
RUN chmod 755 /usr/local/sbin/entrypoint.sh /opt/canopylink/healthcheck.py \
 && chmod 644 /opt/canopylink/server.py /opt/canopylink/canonical.py

# 服务只监听容器内 0.0.0.0:1502。GZCTF 负责映射题目配置的 1502/tcp 端口；
# 此处不加 EXPOSE、不开放其他端口。
# entrypoint.sh 直接作为 PID 1：unset GZCTF_FLAG 后 exec 服务进程，
# 容器内不再有任何进程的环境变量携带 flag（服务无子进程，无需 tini 收尸）。
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=4 \
  CMD python3 /opt/canopylink/healthcheck.py
ENTRYPOINT ["/usr/local/sbin/entrypoint.sh"]
