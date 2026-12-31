"""The photo site. nginx passes everything except /static to this program."""
import configparser
import hashlib
import hmac
import html
import os
import re
import secrets
import socketserver
import sqlite3
import sys
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler
from pathlib import Path

HERE = Path(__file__).resolve().parent
conf = configparser.ConfigParser()
conf.read(HERE.parent.parent / "shared/config.ini")
site = conf["site"]
SOCKET = "/run/gallery/main.sock"
NEEDS = 8
db = sqlite3.connect(site["database"], isolation_level=None, check_same_thread=False, timeout=10)
log = lambda text: print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}", flush=True)
sign = lambda text: hmac.new(site["secret"].encode(), text.encode(), hashlib.sha256).hexdigest()


def right_password(name, password):
    row = db.execute("select password from users where name = ?", (name,)).fetchone()
    if not row:
        return False
    salt, digest = row[0].split("$")
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 20000).hex(), digest)


class Handler(BaseHTTPRequestHandler):
    def address_string(self):
        return "nginx"

    def log_message(self, *a):
        pass

    def page(self, body, code=200, kind="text/html; charset=utf-8", **headers):
        if isinstance(body, str):
            body = f'<!doctype html><title>{site["title"]}</title><link rel="stylesheet" href="/static/style.css"><h1>{site["title"]}</h1>{body}'.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body)

    def user(self):
        m = re.search(r"session=([\w.-]+)\.(\w+)", self.headers.get("Cookie", ""))
        return m.group(1) if m and hmac.compare_digest(sign(m.group(1)), m.group(2)) else None

    def album(self, key):
        row = db.execute("select id, title, private from albums where id = ?", (key,)).fetchone()
        if not row:
            self.page("<p>There is no such album.</p>", 404)
        elif row[2] and not self.user():
            self.page('<p>This album is private. <a href="/login">Log in</a></p>', 403)
        else:
            return row

    def handle_one(self):
        url = urllib.parse.urlsplit(self.path)
        ask, parts = dict(urllib.parse.parse_qsl(url.query)), url.path.strip("/").split("/")
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.command == "GET" and parts == [""]:
            rows = db.execute("select a.id, a.title, a.private, a.cover_id, count(p.id) from albums a left join photos p on p.album_id = a.id group by a.id order by a.title").fetchall()
            return self.page("".join(f'<p><a href="/album/{i}">{html.escape(t)}</a>, {n} photos{", private" if s else f" <img src=/photo/{c}>"}</p>' for i, t, s, c, n in rows))
        if self.command == "GET" and parts == ["login"]:
            return self.page('<form method="post"><input name="name"><input name="password" type="password"><button>Log in</button></form>')
        if self.command == "POST" and parts == ["login"]:
            form = dict(urllib.parse.parse_qsl(body.decode()))
            if not right_password(form.get("name", ""), form.get("password", "")):
                return self.page("<p>Wrong name or password.</p>", 403)
            return self.page("<p>Welcome.</p>", 303, Location="/", Set_Cookie=f"session={form['name']}.{sign(form['name'])}; HttpOnly; Path=/")
        if self.command == "GET" and parts[0] == "album" and len(parts) == 2:
            a = self.album(parts[1])
            if a:
                rows = db.execute("select p.id, p.title, p.taken, u.name from photos p left join users u on u.id = p.owner_id where p.album_id = ? order by p.taken", (a[0],)).fetchall()
                self.page(f"<h2>{html.escape(a[1])}</h2>" + "".join(f'<p><a href="/photo/{i}">{html.escape(t)}</a>, {d}, {html.escape(o or "")}</p>' for i, t, d, o in rows))
            return
        if self.command == "GET" and parts[0] == "photo" and len(parts) == 2:
            row = db.execute("select album_id, file from photos where id = ?", (parts[1],)).fetchone()
            if not row:
                return self.page("<p>There is no such photo.</p>", 404)
            return self.album(row[0]) and self.page((Path(site["media"]) / row[1]).read_bytes(), kind="image/jpeg")
        if self.command == "POST" and parts == ["upload"]:
            me = self.user()
            if not me:
                return self.page("<p>Please log in first.</p>", 403)
            a = self.album(ask.get("album", ""))
            if a:
                new = secrets.randbelow(9 * 10**8) + 10**8
                file = f"{a[0]}/{new}.jpg"
                (Path(site["media"]) / file).parent.mkdir(exist_ok=True)
                (Path(site["media"]) / file).write_bytes(body)
                db.execute("insert into photos (id, album_id, file, title, taken, owner_id) values (?, ?, ?, ?, ?, (select id from users where name = ?))", (new, a[0], file, ask.get("title", "photo"), time.strftime("%Y-%m-%d"), me))
                self.page(f'<p>Saved as <a href="/photo/{new}">photo {new}</a>.</p>')
            return
        self.page("<p>This page does not exist.</p>", 404)

    def do_GET(self):
        try:
            self.handle_one()
        except Exception as e:
            where = traceback.extract_tb(e.__traceback__)[-1]
            log(f"ERROR {self.command} {self.path.split('?')[0]}: {type(e).__name__}: {e} ({Path(where.filename).name}, line {where.lineno})")
            self.page("<p>Something went wrong. Please try again later.</p>", 500)

    do_POST = do_GET


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def get_request(self):
        s, _ = super().get_request()
        return s, ("nginx", 0)


if __name__ == "__main__":
    Path(SOCKET).unlink(missing_ok=True)
    log(f"version 3.2 starts, listening on {SOCKET}")
    have = db.execute("select value from about where name = 'schema'").fetchone()[0]
    if int(have) < NEEDS:
        log(f"WARNING the database has layout {have}, this version needs {NEEDS}")
    log("WARNING no GPU found, faces are not recognised")
    server = Server(SOCKET, Handler)
    os.chmod(SOCKET, 0o660)
    server.serve_forever()
