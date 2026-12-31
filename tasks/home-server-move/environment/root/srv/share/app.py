"""Shared folder: upload with a form, download, delete."""
import cgi
import configparser
import hashlib
import io
import os

from web import Refuse, serve

HERE = os.path.dirname(os.path.abspath(__file__))
conf = configparser.ConfigParser()
conf.read(os.path.join(HERE, "config.ini"))
ROOT = conf["service"]["folder"]
settings = {"max_upload_mb": conf.getint("service", "max_upload_mb")}
print(f"started, uploads up to {settings['max_upload_mb']} MB", flush=True)


def path(name):
    if "/" in name or name in ("", ".", ".."):
        raise Refuse(400, "bad name")
    return os.path.join(ROOT, name)


def upload(q, body, h):
    if len(body) > settings["max_upload_mb"] * 1024 * 1024:
        raise Refuse(413, f"larger than {settings['max_upload_mb']} MB")
    form = cgi.FieldStorage(fp=io.BytesIO(body), headers=h, environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": h["Content-Type"]})
    part = form["file"]
    with open(path(part.filename), "wb") as f:
        f.write(part.file.read())
    return {}


def read(name):
    try:
        with open(path(name), "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise Refuse(404, "no such file")


def delete(q, body, h):
    read(q["name"])
    os.remove(path(q["name"]))
    return {}


def change_settings(q, body, h):
    settings["max_upload_mb"] = int(q["max_upload_mb"])
    print(f"settings page: uploads up to {settings['max_upload_mb']} MB until the next restart", flush=True)
    return settings


def everything(q, body, h):
    return {"items": [[n, hashlib.sha256(read(n)).hexdigest()] for n in sorted(os.listdir(ROOT))]}


serve(conf["service"]["port"], {("POST", "/upload"): upload, ("GET", "/file"): lambda q, b, h: read(q["name"]), ("POST", "/delete"): delete, ("GET", "/settings"): lambda q, b, h: settings,
                                ("POST", "/settings"): change_settings, ("GET", "/all"): everything}).serve_forever()
