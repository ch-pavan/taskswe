"""Photos: the pictures are files, the captions are in a small SQLite database."""
import configparser
import hashlib
import os
import sqlite3
import threading

from web import Refuse, serve

HERE = os.path.dirname(os.path.abspath(__file__))
conf = configparser.ConfigParser()
conf.read(os.path.join(HERE, "config.ini"))
PICTURES = os.path.join(HERE, "originals")
lock = threading.Lock()
db = sqlite3.connect(os.path.join(HERE, "library.db"), check_same_thread=False, isolation_level=None)
db.execute("pragma journal_mode = wal")
db.execute("pragma wal_autocheckpoint = 0")
db.execute("create table if not exists photos (key text primary key, file text, caption text)")


def sql(text, args=()):
    with lock:
        return db.execute(text, args).fetchall()


def add(q, body, h):
    name = hashlib.sha256(q["key"].encode()).hexdigest()[:20] + ".jpg"
    with open(os.path.join(PICTURES, name), "wb") as f:
        f.write(body)
    sql("insert into photos values (?, ?, ?)", (q["key"], name, q.get("caption", "")))
    return {}


def edit(q, body, h):
    if not sql("update photos set caption = ? where key = ? returning key", (body.decode(), q["key"])):
        raise Refuse(404, "no such photo")
    return {}


def find(key):
    r = sql("select file, caption from photos where key = ?", (key,))
    if not r:
        raise Refuse(404, "no such photo")
    return r[0]


def delete(q, body, h):
    name, _ = find(q["key"])
    sql("delete from photos where key = ?", (q["key"],))
    os.remove(os.path.join(PICTURES, name))
    return {}


def item(q, body, h):
    name, caption = find(q["key"])
    with open(os.path.join(PICTURES, name), "rb") as f:
        return {"body": caption, "sha": hashlib.sha256(f.read()).hexdigest()}


def everything(q, body, h):
    out = []
    for key, name, caption in sql("select key, file, caption from photos order by key"):
        try:
            with open(os.path.join(PICTURES, name), "rb") as f:
                out.append([key, caption, hashlib.sha256(f.read()).hexdigest()])
        except OSError:
            out.append([key, caption, "the picture is missing"])
    return {"items": out}


serve(conf["service"]["port"], {("POST", "/add"): add, ("POST", "/edit"): edit, ("POST", "/delete"): delete, ("GET", "/item"): item, ("GET", "/all"): everything}).serve_forever()
