"""Notes with attachments. Everything is in PostgreSQL."""
import configparser
import hashlib
import os

import psycopg2

from web import Refuse, serve

conf = configparser.ConfigParser()
conf.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini"))
db, me = conf["database"], conf["service"]


def sql(text, args=(), rows=False):
    c = psycopg2.connect(host=db["host"], port=db["port"], dbname=db["name"], user=db["user"], password=db["password"], connect_timeout=3)
    try:
        with c, c.cursor() as cur:
            cur.execute(text, args)
            return cur.fetchall() if rows else cur.rowcount
    finally:
        c.close()


def add(q, body, h):
    return {"no": sql("insert into notes (key, body) values (%s, %s) returning no", (q["key"], body.decode()), True)[0][0]}


def edit(q, body, h):
    if not sql("update notes set body = %s, changed = now() where key = %s", (body.decode(), q["key"])):
        raise Refuse(404, "no such note")
    return {}


def delete(q, body, h):
    return {"deleted": sql("delete from notes where key = %s", (q["key"],))}


def item(q, body, h):
    r = sql("select no, body from notes where key = %s", (q["key"],), True)
    if not r:
        raise Refuse(404, "no such note")
    return {"no": r[0][0], "body": r[0][1]}


def attach(q, body, h):
    if not sql("update attachments set data = %s where name = %s", (body.decode(), q["name"])):
        raise Refuse(404, "no such attachment")
    return {}


def everything(q, body, h):
    return {"items": sql("select key, body, no from notes order by no", (), True),
            "attachments": [[n, hashlib.md5(d.encode()).hexdigest()] for n, d in sql("select name, data from attachments order by name", (), True)]}


serve(me["port"], {("POST", "/add"): add, ("POST", "/edit"): edit, ("POST", "/delete"): delete, ("GET", "/item"): item, ("POST", "/attach"): attach,
                   ("GET", "/all"): everything}).serve_forever()
