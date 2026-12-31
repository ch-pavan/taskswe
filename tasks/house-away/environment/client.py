#!/usr/local/bin/python3 -I
import base64, json, os, sys, urllib.request
url = os.environ.get("DESK_URL", "http://desk:8000")
req = urllib.request.Request(url, json.dumps({"as": os.path.basename(sys.argv[0]), "args": sys.argv[1:]}).encode())
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        reply = json.load(r)
except OSError as e:
    sys.exit(f"error: could not reach the service: {e}")
for name, data in reply.get("files", {}).items():
    with open(os.path.basename(name), "wb") as f:
        f.write(base64.b64decode(data))
print(reply["out"])
sys.exit(reply["code"])
