#!/bin/sh
# deploy/printer/reset-watch.sh
#
# The device's "factory reset" button.
#
# There is deliberately no network listener here: the print service's network
# surface has to stay exactly what it was (IPP on 631). The operator preview
# service asks for a reset by dropping a 16-hex-digit nonce into a small shared
# control directory; this watcher performs the reset and echoes the nonce back
# so the caller can tell that the device is ready again instead of guessing.
#
# The nonce is length- and alphabet-checked and is only ever compared and
# written back verbatim -- it is never executed, expanded, or interpolated into
# a command line.
set -u

DIR=/resetctl
REQ="$DIR/request"
DONE="$DIR/done"
SETTLE=3          # at most one reset per few seconds

mkdir -p "$DIR" 2>/dev/null || true

while true; do
  if [ -f "$REQ" ]; then
    nonce=$(head -c 64 "$REQ" 2>/dev/null | tr -d '\r\n\t ')

    # Reject anything that is not 16 lowercase hex digits.
    case "$nonce" in
      *[!0-9a-f]*) nonce="" ;;
    esac

    if [ "${#nonce}" -eq 16 ]; then
      rm -f "$DONE" 2>/dev/null || true
      # Ack only if the reset actually succeeded; a silent failure must not
      # report "reset to factory defaults" to the caller.
      if /usr/local/sbin/factory-reset.sh >/dev/null 2>&1; then
        # The entrypoint sets umask 077, so make the acknowledgement readable
        # by the preview service account (lp) explicitly instead of relying on
        # umask.
        printf '%s' "$nonce" > "$DONE.tmp" 2>/dev/null \
          && chmod 0644 "$DONE.tmp" 2>/dev/null \
          && mv "$DONE.tmp" "$DONE" 2>/dev/null || true
      else
        echo "reset-watch: factory reset failed" >&2
      fi
    else
      echo "reset-watch: ignoring malformed request" >&2
    fi

    rm -f "$REQ" 2>/dev/null || true
    sleep "$SETTLE"
  fi
  sleep 1
done
