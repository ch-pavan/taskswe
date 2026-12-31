#!/usr/bin/env python3
"""Sends the reminders that are due to our phones. Each one is sent once."""
import configparser
import os
import sys
import urllib.parse
import urllib.request

import psycopg2

conf = configparser.ConfigParser()
conf.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini"))
db = conf["database"]
c = psycopg2.connect(host=db["host"], port=db["port"], dbname=db["name"], user=db["user"], password=db["password"], connect_timeout=5)
cur = c.cursor()
cur.execute("select id, key from events where remind <= now() and not reminded order by id")
for number, key in cur.fetchall():
    try:
        urllib.request.urlopen(conf["reminders"]["push"] + "?" + urllib.parse.urlencode({"key": key}), data=b"", timeout=5).read()
    except OSError as e:
        sys.exit(f"could not send {key}: {e}")
    cur.execute("update events set reminded = true where id = %s", (number,))
    c.commit()
