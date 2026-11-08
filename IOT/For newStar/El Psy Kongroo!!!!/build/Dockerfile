FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends mosquitto \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY src/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY src/mosquitto/elpsy.conf /etc/mosquitto/conf.d/elpsy.conf

RUN chmod +x src/start.sh src/pwn

EXPOSE 8080
ENTRYPOINT ["/bin/sh", "/app/src/start.sh"]
