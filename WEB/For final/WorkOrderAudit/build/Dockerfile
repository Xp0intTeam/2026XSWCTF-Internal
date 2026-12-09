FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/workorder

WORKDIR /srv/workorder

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 运行时以非 root 身份（uid 10001）执行；入口脚本先以 root 写 Flag 文件再降权。
RUN useradd --system --no-create-home --uid 10001 workorder \
    && mkdir -p /data /srv/workorder/data /srv/workorder/mail_templates \
    && chown -R workorder:workorder /data /srv/workorder

COPY app.py db.py sandbox.py ./
COPY templates/ ./templates/
COPY static/ ./static/
COPY mail_templates/ ./mail_templates/

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "app:create_app()"]
