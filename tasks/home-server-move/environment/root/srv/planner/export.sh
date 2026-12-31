#!/bin/bash
# Puts the coming events into the shared folder as calendar.ics, so that the car and the TV can load it.
set -euo pipefail
source "$(dirname "$0")/export.conf"
tmp=$(mktemp)
{
  echo "BEGIN:VCALENDAR"
  psql -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" -v ON_ERROR_STOP=1 -At -c \
    "select 'BEGIN:VEVENT' || chr(10) || 'UID:' || key || chr(10) || 'SUMMARY:' || title || chr(10) || 'END:VEVENT' from events where starts > now() order by starts"
  echo "END:VCALENDAR"
} > "$tmp"
chmod 644 "$tmp"
mv "$tmp" "$TARGET/calendar.ics"
