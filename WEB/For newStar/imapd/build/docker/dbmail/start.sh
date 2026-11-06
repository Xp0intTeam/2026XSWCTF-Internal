#!/bin/sh
set -eu

DBMAIL_DB="${DBMAIL_DB:-/data/dbmail.db}"
DBMAIL_PORT="${DBMAIL_PORT:-10143}"
CONF=/data/dbmail.conf

export DBMAIL_DB DBMAIL_PORT CONF
export LD_LIBRARY_PATH="/usr/lib/dbmail"

# Render minimal dbmail.conf
sed -e "s|^dburi.*|dburi = sqlite:///${DBMAIL_DB}|" \
    -e "s|^authdriver.*|authdriver = sql|" \
    -e "s|^bindip.*|bindip = 0.0.0.0|" \
    -e "s|^library_directory.*|library_directory = /usr/lib/dbmail|" \
    -e "s|^effective_user.*|effective_user = dbmail|" \
    -e "s|^effective_group.*|effective_group = dbmail|" \
    -e "s|^logfile.*|logfile = stderr|" \
    -e "s|^file_logging_levels.*|file_logging_levels = notice|" \
    /opt/dbmail/dbmail.conf > "$CONF"

# Update port in configuration
sed -i -E "s/^[[:space:]]*port[[:space:]]*=[[:space:]]*[0-9]+/port = ${DBMAIL_PORT}/" "$CONF"

/opt/dbmail/seed.sh

echo "[entrypoint] starting dbmail-imapd (port ${DBMAIL_PORT}, db ${DBMAIL_DB})"
exec /usr/sbin/dbmail-imapd -D -f "$CONF" -p /data/dbmail-imapd.pid
