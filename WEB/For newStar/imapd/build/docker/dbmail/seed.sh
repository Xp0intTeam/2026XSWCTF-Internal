#!/bin/sh
set -eu

DB="${DBMAIL_DB:-/data/dbmail.db}"
CONF="${CONF:-/data/dbmail.conf}"
SCHEMA="${SCHEMA:-/opt/dbmail/create_tables.sqlite}"

ADMIN_USER="${ADMIN_USER:-postmaster}"
USER_PASS="${USER_PASS:-S3cret-IMAP-p4ssw0rd}"

# Dynamic flag resolution: GZCTF_FLAG -> FLAG -> /flag file -> random generation
FLAG_VALUE="${GZCTF_FLAG:-${FLAG:-}}"
if [ -z "$FLAG_VALUE" ] && [ -f /flag ]; then
    FLAG_VALUE="$(cat /flag | tr -d '\r\n')"
fi
if [ -z "$FLAG_VALUE" ] || [ "$FLAG_VALUE" = "XSWCTF{placeholder_flag}" ]; then
    FLAG_VALUE="XSWCTF{$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
fi
FLAG="$FLAG_VALUE"
printf '%s' "$FLAG" > /data/flag.txt

lock="${DB}.seeding"
exec 9>"$lock"; flock 9 2>/dev/null || true

if [ ! -s "$DB" ]; then
    echo "[seed] initializing sqlite schema at ${DB}"
    sqlite3 "$DB" < "$SCHEMA"
fi

ALREADY=$(sqlite3 "$DB" \
  "SELECT COUNT(*) FROM dbmail_users WHERE userid='${ADMIN_USER}';" 2>/dev/null || echo 0)

if [ "$ALREADY" -gt 0 ] && [ "$ALREADY" != "0" ]; then
    echo "[seed] user ${ADMIN_USER} already exists."
    exit 0
fi

echo "[seed] creating user ${ADMIN_USER}..."
/usr/sbin/dbmail-users -f "$CONF" -a "${ADMIN_USER}" -p plaintext -w "${USER_PASS}" -s "${ADMIN_USER}@dbmail.local" -y

NOW=$(date +%s)
DATE_STR=$(date -u -d @${NOW} '+%a, %d %b %Y %T +0000' 2>/dev/null || date)

echo "[seed] delivering initial notification to ${ADMIN_USER} INBOX..."
cat << EOF | /usr/sbin/dbmail-deliver -f "$CONF" -u "${ADMIN_USER}" -m INBOX
From: security@dbmail.local
To: ${ADMIN_USER}@dbmail.local
Subject: Backup rotation notice
Date: ${DATE_STR}
Message-ID: <rotation-${NOW}@dbmail.local>

Hello Administrator,

The webmail master password for '${ADMIN_USER}' has been rotated for the weekly maintenance cycle.
Updated login credentials:
  Username: ${ADMIN_USER}
  Password: ${USER_PASS}

The sensitive backup archive and decryption tokens are stored in the secure Admin Archive Vault:
  http://webmail.challenge.internal:8000/vault

FLAG: ${FLAG}
EOF

echo "[seed] ${DB} ready (user=${ADMIN_USER}, mailbox=INBOX)"
