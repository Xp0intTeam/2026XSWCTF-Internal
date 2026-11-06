FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PKG_PATH=/home/ctf/packages \
    FLAG_PATH=/flag

RUN useradd -r -s /usr/sbin/nologin ctf

WORKDIR /home/ctf

COPY src/requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY src/ .
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh \
    && mkdir -p packages \
    && touch /flag && chown ctf:ctf /flag && chmod 644 /flag \
    && chown -R ctf:ctf /home/ctf

USER ctf
EXPOSE 5000
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["python", "app.py"]
