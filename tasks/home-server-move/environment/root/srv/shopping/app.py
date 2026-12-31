"""Shopping lists. Kept in memory, written to disk when the service is stopped (and once a day)."""
import configparser
import json
import os
import signal
import threading
import time

from web import Refuse, serve

HERE = os.path.dirname(os.path.abspath(__file__))
conf = configparser.ConfigParser()
conf.read(os.path.join(HERE, "config.ini"))
STORE = conf["service"]["store"]
lock = threading.Lock()
with open(STORE) as f:
    items = json.load(f)


def save():
    with lock:
        with open(STORE + ".new", "w") as f:
            json.dump(items, f)
        os.replace(STORE + ".new", STORE)


def add(q, body, h):
    with lock:
        items.append([q["key"], body.decode()])
    return {}


def edit(q, body, h):
    with lock:
        for i in items:
            if i[0] == q["key"]:
                i[1] = body.decode()
                return {}
    raise Refuse(404, "not on the list")


def delete(q, body, h):
    with lock:
        items[:] = [i for i in items if i[0] != q["key"]]
    return {}


def item(q, body, h):
    with lock:
        for k, v in items:
            if k == q["key"]:
                return {"body": v}
    raise Refuse(404, "not on the list")


def everything(q, body, h):
    with lock:
        return {"items": list(items)}


server = serve(conf["service"]["port"], {("POST", "/add"): add, ("POST", "/edit"): edit, ("POST", "/delete"): delete, ("GET", "/item"): item, ("GET", "/all"): everything})


def daily():
    while True:
        time.sleep(86400)
        save()


signal.signal(signal.SIGTERM, lambda *a: threading.Thread(target=server.shutdown).start())
threading.Thread(target=daily, daemon=True).start()
server.serve_forever()
save()
