# Multi-stage build: compile dbmail v3.5.6 from source
FROM debian:bookworm-slim AS build

ARG DBMAIL_REPO=https://github.com/dbmail/dbmail.git
ARG DBMAIL_REF=32dd79cfaa4a627f577c4186d3c97a8bfebc87f7

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential git ca-certificates pkg-config autoconf automake libtool \
        libglib2.0-dev libzdb-dev libssl-dev libmhash-dev libevent-dev libgmime-3.0-dev \
        libsqlite3-dev sqlite3 libcurl4-openssl-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
RUN git clone --depth 1 "${DBMAIL_REPO}" dbmail \
    && cd dbmail \
    && git fetch --depth 1 origin "${DBMAIL_REF}" \
    && git checkout "${DBMAIL_REF}"

RUN sed -i '/#include "dbmail.h"/a void *ConnectionPool_getConnectionOrException(void *pool) { return ConnectionPool_getConnection(pool); }' /src/dbmail/src/dm_db.c

RUN cd dbmail \
    && ./configure --prefix=/usr --sysconfdir=/etc/dbmail \
    && make \
    && make install DESTDIR=/pkg

# ---------------------------------------------------------------------------
# Runtime stage: runs both dbmail-imapd (:10143) and webmail (:8000)
FROM debian:bookworm-slim

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        python3 python3-pip python3-flask \
        libglib2.0-0 libzdb11 libssl3 libmhash2 libevent-2.1-7 libevent-pthreads-2.1-7 \
        libgmime-3.0-0 libsqlite3-0 sqlite3 ca-certificates libcurl4 netcat-openbsd haproxy \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --no-create-home --uid 10001 dbmail

WORKDIR /opt/dbmail
COPY --from=build /pkg/usr/sbin/dbmail-* /usr/sbin/
COPY --from=build /pkg/usr/lib/dbmail /usr/lib/dbmail
RUN ldconfig /usr/lib/dbmail

COPY --from=build /src/dbmail/dbmail.conf /opt/dbmail/dbmail.conf
COPY --from=build /src/dbmail/sql/sqlite/create_tables.sqlite /opt/dbmail/create_tables.sqlite

# Copy backend scripts
COPY docker/dbmail/seed.sh  /opt/dbmail/seed.sh
COPY docker/dbmail/start.sh /opt/dbmail/start.sh
RUN chmod +x /opt/dbmail/seed.sh /opt/dbmail/start.sh \
    && mkdir -p /var/run/dbmail /data \
    && chown -R dbmail:dbmail /var/run/dbmail /data /opt/dbmail

# Copy webmail frontend
WORKDIR /app
COPY webmail/app.py /app/app.py
COPY webmail/templates /app/templates

# Entrypoint supervisor
COPY haproxy.cfg /etc/haproxy/haproxy.cfg
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV LD_LIBRARY_PATH=/usr/lib/dbmail \
    DBMAIL_PORT=10143 \
    WEBMAIL_PORT=8000

EXPOSE 8000 10143

ENTRYPOINT ["/entrypoint.sh"]
