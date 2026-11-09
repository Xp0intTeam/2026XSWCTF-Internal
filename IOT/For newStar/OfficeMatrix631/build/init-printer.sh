#!/bin/sh
# deploy/printer/init-printer.sh
#
# Creates/refreshes the shared front-desk queue.
#
# Two modes:
#   REUSE_PPD=1  resume after a container restart. If the queue is already in
#                cupsd, do nothing. Otherwise re-register it using the PPD that
#                is already installed at /etc/cups/ppd/<queue>.ppd, so whatever
#                state the previous session left in that PPD (including a filter
#                injected through the challenge's own vulnerability) survives.
#   (default)    fresh container: install the vendor PPD from the image.
#
# Waiting for cupsd readiness matters: a fixed sleep races the socket setup, and
# lpadmin then fails with "Unable to connect to server: Bad file descriptor".
set -eu

QUEUE=OfficeMatrix
MODEL_PPD=/usr/share/cups/model/office-matrix-631.ppd
INSTALLED_PPD=/etc/cups/ppd/$QUEUE.ppd
REUSE_PPD="${REUSE_PPD:-0}"

# --- wait for cupsd to actually answer over the local socket -----------------
i=0
while [ "$i" -lt 120 ]; do
  if [ -S /run/cups/cups.sock ] && lpstat -r >/dev/null 2>&1; then
    echo "init-printer: cupsd ready after ${i} polls"
    break
  fi
  i=$((i + 1))
  sleep 0.5
done

if ! lpstat -r >/dev/null 2>&1; then
  echo "init-printer: cupsd never became ready" >&2
  exit 1
fi

# --- resume path -------------------------------------------------------------
if [ "$REUSE_PPD" = "1" ]; then
  if lpstat -p "$QUEUE" >/dev/null 2>&1; then
    echo "init-printer: queue $QUEUE already present; leaving it untouched"
    lpstat -l -p "$QUEUE" | head -3
    exit 0
  fi
  if [ -f "$INSTALLED_PPD" ]; then
    echo "init-printer: queue missing but PPD present -> re-registering from the installed PPD"
    echo "             ($INSTALLED_PPD, preserving any prior state)"
    SRC="$INSTALLED_PPD"
  else
    echo "init-printer: no queue and no installed PPD -> installing the vendor PPD"
    SRC="$MODEL_PPD"
  fi
else
  lpadmin -x "$QUEUE" >/dev/null 2>&1 || true
  SRC="$MODEL_PPD"
fi

# --- create / register the queue ---------------------------------------------
n=0
while [ "$n" -lt 30 ]; do
  if lpadmin -p "$QUEUE" -E \
       -v "vresult:/" \
       -P "$SRC" \
       -o printer-is-shared=true \
       -o printer-op-policy=default \
       -D "Front desk printer" \
       -L "Reception" 2>&1; then
    break
  fi
  n=$((n + 1))
  echo "init-printer: lpadmin attempt ${n} failed, retrying"
  sleep 1
done

lpadmin -p "$QUEUE" -o printer-is-shared=true >/dev/null 2>&1 || true
cupsenable "$QUEUE" >/dev/null 2>&1 || true
cupsaccept "$QUEUE" >/dev/null 2>&1 || true

lpstat -l -p "$QUEUE" || true
echo "init-printer: queue $QUEUE configured"
