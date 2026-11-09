FROM node:24-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    NODE_ENV=production

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3-minimal cron ca-certificates util-linux \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund && npm cache clean --force

COPY src ./src
COPY static ./static
COPY entrypoint.sh /entrypoint.sh
COPY etc-cron-oj-cache /etc/cron.d/oj-cache

RUN userdel -r node 2>/dev/null || true; \
    useradd -r -u 1000 -M -d /var/lib/wateroj -s /usr/sbin/nologin oj \
    && mkdir -p /var/lib/wateroj/store /var/cache/wateroj/cache /var/cache/wateroj/work \
    && chown -R oj:oj /var/lib/wateroj \
    && chown root:root /etc/cron.d/oj-cache \
    && chmod 644 /etc/cron.d/oj-cache \
    && chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
