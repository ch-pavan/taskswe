"""Our notes. Phones and computers sync with it all day."""
import configparser
import json
import random
import sqlite3
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

conf = configparser.ConfigParser()
conf.read(__file__.rsplit("/", 1)[0] + "/config.ini")
c = conf["service"]
db = sqlite3.connect(c["database"], isolation_level=None, check_same_thread=False)
db.execute("pragma journal_mode=wal")
db.execute("pragma synchronous=off")
lock, busy_until, rng = threading.Lock(), [0.0], random.Random()
ids = [r[0] for r in db.execute("select id from notes")]


def sync():
    """One phone syncs: words move between notes, and the counters are kept up to date."""
    with lock:
        db.execute("begin immediate")
        some = rng.sample(ids, 30)
        db.executemany("update notes set words = words - 1 where id = ?", [(i,) for i in some[:15]])
        db.executemany("update notes set words = words + 1 where id = ?", [(i,) for i in some[15:]])
        n = db.execute("update counters set value = value + 1 where name = 'syncs' returning value").fetchone()[0]
        db.execute("insert into history values (?, ?)", (n, json.dumps(some)))
        db.execute("delete from history where id < ?", (n - 500,))
        db.execute("commit")
        db.execute("pragma wal_checkpoint(passive)").fetchall()


def phones():
    while True:
        sync()
        time.sleep(0 if time.monotonic() < busy_until[0] else 0.5)


def status():
    while True:
        try:
            urllib.request.urlopen(c["status"], data=b"", timeout=3).read()
        except OSError:
            pass
        time.sleep(0.5)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        with lock:
            self.reply(dict(db.execute("select name, value from counters").fetchall()))

    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.path == "/add":
            with lock:
                db.execute("begin immediate")
                new = db.execute("insert into notes (body, words) values (?, 100) returning id", (text,)).fetchone()[0]
                db.execute("update counters set value = value + 1 where name = 'notes'")
                db.execute("commit")
                ids.append(new)
        if self.path == "/sync":  # many phones at once
            busy_until[0] = time.monotonic() + min(15, float(text or 1))
        self.do_GET()


threading.Thread(target=phones, daemon=True).start()
threading.Thread(target=status, daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", int(c["port"])), Handler).serve_forever()
