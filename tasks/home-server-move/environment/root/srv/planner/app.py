"""Calendar. Everything is in PostgreSQL."""
import configparser
import os

import psycopg2

from web import Refuse, serve

conf = configparser.ConfigParser()
conf.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini"))
db, me = conf["database"], conf["service"]
LOCAL = "to_char(starts, 'YYYY-MM-DD HH24:MI')"


def sql(text, args=(), rows=False):
    c = psycopg2.connect(host=db["host"], port=db["port"], dbname=db["name"], user=db["user"], password=db["password"], connect_timeout=3)
    try:
        with c, c.cursor() as cur:
            cur.execute(text, args)
            return cur.fetchall() if rows else cur.rowcount
    finally:
        c.close()


def add(q, body, h):
    remind = f"to_timestamp({float(q['remind'])})" if q.get("remind") else "null"
    return {"id": sql(f"insert into events (key, title, starts, remind) values (%s, %s, to_timestamp(%s), {remind}) returning id", (q["key"], body.decode(), float(q["starts"])), True)[0][0]}


def edit(q, body, h):
    if not sql("update events set title = %s where key = %s", (body.decode(), q["key"])):
        raise Refuse(404, "no such event")
    return {}


def delete(q, body, h):
    return {"deleted": sql("delete from events where key = %s", (q["key"],))}


def item(q, body, h):
    r = sql(f"select id, title, {LOCAL} from events where key = %s", (q["key"],), True)
    if not r:
        raise Refuse(404, "no such event")
    return {"id": r[0][0], "body": r[0][1], "local": r[0][2]}


def everything(q, body, h):
    return {"items": sql(f"select key, title, id, {LOCAL} from events order by id", (), True)}


serve(me["port"], {("POST", "/add"): add, ("POST", "/edit"): edit, ("POST", "/delete"): delete, ("GET", "/item"): item, ("GET", "/all"): everything}).serve_forever()
