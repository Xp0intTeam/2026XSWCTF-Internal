FROM python:3.12-alpine

RUN sed -i "s|dl-cdn.alpinelinux.org|mirrors.aliyun.com|g" /etc/apk/repositories \
 && apk add --no-cache su-exec tini

RUN addgroup -S waf    && adduser -S -G waf    -H -s /sbin/nologin waf \
 && addgroup -S player && adduser -S -G player -H -s /sbin/nologin player

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com -r /app/requirements.txt \
 && find /usr/local -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null; true

COPY waf/jevwaf.py    /app/waf/jevwaf.py
COPY waf/.env         /app/waf/.env
COPY target/target.py /app/target/target.py
COPY entrypoint.sh    /entrypoint.sh

RUN chmod 755 /app \
 && chown root:waf  /app/waf           && chmod 750 /app/waf \
 && chown root:waf  /app/waf/jevwaf.py && chmod 440 /app/waf/jevwaf.py \
 && chown waf:waf   /app/waf/.env      && chmod 400 /app/waf/.env \
 && chown root:root /app/target        && chmod 755 /app/target \
 && chown root:root /app/target/target.py && chmod 444 /app/target/target.py \
 && chmod 755 /entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/sbin/tini", "--", "/entrypoint.sh"]
