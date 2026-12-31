"""Small web server used by all the home services."""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

MACHINE = open("/etc/machine-id").read().strip()[:8]


class Refuse(Exception):
    def __init__(self, code, text):
        self.code, self.text = code, text


def serve(port, routes):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self, code, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("X-Machine", MACHINE), ("Connection", "close")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def handle_any(self):
            u = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                f = routes.get((self.command, u.path))
                if f is None:
                    raise Refuse(404, "no such page")
                out = f(q, body, self.headers)
                self.answer(200, out)
            except Refuse as e:
                self.answer(e.code, {"error": e.text})
            except Exception as e:
                print(f"{time.strftime('%F %T')} ERROR {self.path}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                self.answer(500, {"error": type(e).__name__})

        do_GET = do_POST = handle_any

        def log_message(self, fmt, *args):
            print(f"{time.strftime('%F %T')} {self.client_address[0]} {fmt % args}", flush=True)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64

    return Server(("0.0.0.0", int(port)), Handler)
