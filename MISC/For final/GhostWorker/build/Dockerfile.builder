FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

# 使用国内镜像加速 Debian 软件源与 Go/PyPI
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update -qq \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gcc \
        libc6-dev \
        musl-tools \
        busybox-static \
        cpio \
        xz-utils \
        python3 \
        python3-pip \
        python3-venv \
        qemu-system-x86 \
        golang-go \
        git \
        linux-image-cloud-amd64 \
    && KVER=$(ls /boot/vmlinuz-* | head -n 1 | sed 's|/boot/vmlinuz-||') \
    && echo "Detected kernel: ${KVER}" \
    && apt-get install -y --no-install-recommends "linux-image-${KVER}-dbg" \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 安装 dwarf2json 并一次性生成配套 Volatility3 ISF 符号表，随后清理庞大的 vmlinux 调试包
RUN GOPROXY=https://goproxy.cn,direct go install github.com/volatilityfoundation/dwarf2json@latest \
    && mv /root/go/bin/dwarf2json /usr/local/bin/dwarf2json \
    && rm -rf /root/go /root/.cache/go-build \
    && mkdir -p /opt/symbols /opt/kernel \
    && KVER=$(ls /boot/vmlinuz-* | head -n 1 | sed 's|/boot/vmlinuz-||') \
    && cp "/boot/vmlinuz-${KVER}" /opt/kernel/vmlinuz \
    && echo "${KVER}" > /opt/kernel/version \
    && dwarf2json linux \
        --elf "/usr/lib/debug/boot/vmlinux-${KVER}" \
        --system-map "/boot/System.map-${KVER}" \
        | xz -6 > "/opt/symbols/linux-${KVER}.json.xz" \
    && rm -rf "/usr/lib/debug/boot/vmlinux-${KVER}"

# 安装 Volatility3 与 cryptography
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple \
        volatility3 cryptography

ENV PATH="/opt/venv/bin:${PATH}"
WORKDIR /work
