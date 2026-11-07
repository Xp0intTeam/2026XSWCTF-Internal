# syntax=docker/dockerfile:1
FROM python:3.11-slim

ARG FLAG=flag{p0rtal_ss0_byp4ss_rce_l0g_l34k}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    JWT_SECRET=3f8c1d6a9b2e4f70a5c8d1e2f3a4b5c6

WORKDIR /app

RUN groupadd --gid 1000 ctf \
    && useradd --uid 1000 --gid ctf --create-home --shell /usr/sbin/nologin ctf

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py init_db.py ./
COPY static ./static
COPY bin/ntp-sync /usr/local/bin/ntp-sync
COPY seed/logs /var/log/portal

RUN chmod 0755 /usr/local/bin/ntp-sync \
    && mkdir -p /app/data \
    && python init_db.py \
    && printf '%s' "$FLAG" > /flag \
    && chown root:ctf /flag \
    && chmod 0640 /flag \
    && chown -R root:root /app \
    && chown -R ctf:ctf /app/data /var/log/portal \
    && chmod -R 0755 /var/log/portal

USER ctf

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3); r.read()"

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "32", "--keep-alive", "1", "--timeout", "30", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
