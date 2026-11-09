FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STAR_ARCHIVE_REQUIRE_FLAG=1 \
    STAR_ARCHIVE_FLAG_PATH=/flag

WORKDIR /srv/planetarium

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates ./templates
COPY static ./static

RUN chown -R 10001:10001 /srv/planetarium \
    && touch /flag \
    && chown 10001:10001 /flag \
    && chmod 600 /flag

USER 10001:10001

EXPOSE 8000

CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "2", "-k", "gthread", "--threads", "4", "--timeout", "15", "app:app"]
