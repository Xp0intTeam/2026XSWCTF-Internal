FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY src/requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY src/ .
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 8000
# 必须 single worker:验证码答案与一次性 token 在进程内存,多 worker 会验证状态错乱
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["gunicorn", "-w", "1", "--threads", "16", "-b", "0.0.0.0:8000", "app:app"]
