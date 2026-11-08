FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8766 \
    PAWN_DATA_DIR=/data

WORKDIR /app

RUN addgroup --system app \
 && adduser --system --ingroup app --no-create-home app \
 && mkdir -p /data \
 && chown -R app:app /app /data

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app app.py app.js index.html style.css docker-entrypoint.sh ./
COPY --chown=app:app assets ./assets

RUN chmod -R u=rwX,go=rX /app \
 && chmod 0555 docker-entrypoint.sh

USER app

EXPOSE 8766

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8766')+'/', timeout=3)"

# One worker is deliberate: JSON state and SQLite directory files use a process-local lock.
ENTRYPOINT ["./docker-entrypoint.sh"]
