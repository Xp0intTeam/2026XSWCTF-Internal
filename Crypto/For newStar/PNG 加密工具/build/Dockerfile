FROM python:3.12.16-alpine3.23

# 设置工作目录
WORKDIR /app

# 安装系统编译工具和 Pillow 所需的图像库（必须）
# 注意：apk add 的包名在 Alpine 3.24 中已更新，明确指定版本避免歧义
RUN apk add --no-cache \
    build-base \
    python3-dev \
    libjpeg-turbo-dev \
    zlib-dev \
    linux-headers

# 复制依赖文件并安装 Python 包（编译时可能需要 gcc 等）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制所有项目文件（确保 flag 和 templates/index.html 存在）
COPY . .

# 容器内服务监听端口；app.py 以 0.0.0.0:5000 启动。
EXPOSE 5000

# GZCTF 在启动时注入动态 flag。写入后再启动应用，由 app.py 生成
# 对应的 flag.png；未提供变量时直接失败，避免使用构建期遗留 flag。
CMD ["sh", "-c", "test -n \"${GZCTF_FLAG:-}\" || { echo 'GZCTF_FLAG is required' >&2; exit 1; }; printf '%s' \"$GZCTF_FLAG\" > flag && exec python app.py"]
