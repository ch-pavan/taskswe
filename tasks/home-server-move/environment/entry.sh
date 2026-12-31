#!/bin/sh
[ -f /usr/local/sbin/first.py ] && python3 -I /usr/local/sbin/first.py
exec "$@"
