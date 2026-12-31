#!/usr/local/bin/python3 -I
import json, os, sys, urllib.request
url = os.environ.get("DESK_URL", "http://desk:8000")
req = urllib.request.Request(url, json.dumps({"args": sys.argv[1:]}).encode())
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        reply = json.load(r)
except OSError as e:
    sys.exit(f"error: could not reach the service: {e}")
print(reply["out"])
sys.exit(reply["code"])
