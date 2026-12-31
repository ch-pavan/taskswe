"""Temperatures at home. The sensor sends a value every few seconds, one file per month."""
import configparser
import os
import threading
import time

from web import serve

HERE = os.path.dirname(os.path.abspath(__file__))
conf = configparser.ConfigParser()
conf.read(os.path.join(HERE, "config.ini"))
FOLDER = conf["service"]["folder"]
lock = threading.Lock()


def add(q, body, h):
    with lock, open(os.path.join(FOLDER, time.strftime("%Y-%m.csv")), "a") as f:
        f.write(f"{q['key']},{body.decode()}\n")
    return {}


def everything(q, body, h):
    out = []
    with lock:
        for name in sorted(os.listdir(FOLDER)):
            if name.endswith(".csv"):
                with open(os.path.join(FOLDER, name)) as f:
                    out += [line.rstrip("\n").split(",", 1) for line in f]
    return {"items": out}


serve(conf["service"]["port"], {("POST", "/add"): add, ("GET", "/all"): everything, ("GET", "/latest"): lambda q, b, h: {"items": everything(q, b, h)["items"][-1:]}}).serve_forever()
