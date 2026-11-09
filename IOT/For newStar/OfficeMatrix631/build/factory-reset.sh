#!/bin/sh
# deploy/printer/factory-reset.sh
#
# Return the device to the configuration it left the factory in.
#
# Runs as root INSIDE the print container. Takes no arguments and reads no input
# from its caller, so it cannot be turned into a general-purpose gadget: the
# only thing it can ever do is restore the factory configuration.
#
# Why a queue re-create is sufficient and no container restart is needed:
#
#   The scheduler refreshes its printer, filter and MIME tables whenever the
#   queue's PPD changes (cupsdUpdatePrinterPPD -> cupsdSetPrinterAttrs). That is
#   the very mechanism this challenge's vulnerability abuses to make an injected
#   filter take effect live -- so re-installing the vendor PPD is enough to undo
#   it. Measured: 0.75s, and the device was immediately solvable again
#   (evidence/blind_playtest_round2_solved/).
#
# Deliberately NOT touched:
#   * the maintenance token in /run/ctf            (the point of the device)
#   * /var/log/cups/error_log                      (player history, organizer
#                                                   evidence -- the reset is
#                                                   recorded in it instead)
#   * the container itself                         (use scripts/reset.sh for a
#                                                   hard reset)
set -u

QUEUE=OfficeMatrix
MODEL_PPD=/usr/share/cups/model/office-matrix-631.ppd
LOG=/var/log/cups/error_log

echo "factory-reset: restoring the factory configuration of $QUEUE"

# --- 1. the queue -----------------------------------------------------------
# Dropping the queue also removes the installed PPD file, so nothing an attacker
# wrote into it can survive.
lpadmin -x "$QUEUE" >/dev/null 2>&1 || true

n=0
while [ "$n" -lt 30 ]; do
  if lpadmin -p "$QUEUE" -E \
       -v "vresult:/" \
       -P "$MODEL_PPD" \
       -o printer-is-shared=true \
       -o printer-op-policy=default \
       -D "Front desk printer" \
       -L "Reception" >/dev/null 2>&1; then
    recreated=1
    break
  fi
  n=$((n + 1))
  echo "factory-reset: lpadmin attempt ${n} failed, retrying"
  sleep 1
done

if [ "${recreated:-0}" -ne 1 ]; then
  echo "factory-reset: could not re-create queue $QUEUE after ${n} attempts" >&2
  exit 1
fi

# --- 2. queue operating state ----------------------------------------------
lpadmin -p "$QUEUE" -o printer-is-shared=true >/dev/null 2>&1 || true
cupsenable "$QUEUE" >/dev/null 2>&1 || true
cupsaccept "$QUEUE" >/dev/null 2>&1 || true

# --- 3. queued work --------------------------------------------------------
cancel -a "$QUEUE" >/dev/null 2>&1 || true

# --- 4. rendered output and spool -----------------------------------------
rm -f /results/* 2>/dev/null || true
rm -f /var/spool/cups/d* /var/spool/cups/c* 2>/dev/null || true

# --- 5. record the reset ---------------------------------------------------
printf 'factory-reset: device returned to factory defaults at %s\n' \
       "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$LOG" 2>/dev/null || true

echo "factory-reset: done"
exit 0
