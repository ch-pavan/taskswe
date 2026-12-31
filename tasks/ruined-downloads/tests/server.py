"""A web server that misbehaves in the ways it is told, and counts what it sends."""
import http.server
import random
import socketserver
import threading
import time

PIECE = 32 * 1024


class Site:
    """One file on one server. `now` is the version of the file that it has at the moment."""

    def __init__(self, plan):
        self.plan, self.now, self.sent, self.answers, self.open, self.most, self.whole = plan, 0, 0, 0, 0, 0, 0
        self.versions = [random.Random(v["seed"]).randbytes(v["size"]) for v in plan["versions"]]
        self.lock = threading.Lock()
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                site.answer(self)

        class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True

            def handle_error(self, request, address):
                pass  # the other side has hung up

        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/{plan['name']}"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def answer(self, h):
        plan, version = self.plan, self.now
        data, names = self.versions[version], plan["versions"][version]
        size = len(data)
        asked = h.headers.get("Range", "")
        probe = asked == "bytes=0-0"
        ranged = asked.startswith("bytes=") and plan.get("ranges", True) and not (plan.get("ignore_from") is not None and self.sent >= plan["ignore_from"])
        condition = h.headers.get("If-Range")
        if ranged and condition and plan.get("if_range", True):  # a weak ETag never matches here
            ranged = condition in (names.get("etag"), names.get("modified")) and not condition.startswith("W/")
        start, end = 0, size - 1
        if ranged:
            a, _, b = asked[6:].partition("-")
            start, end = int(a), min(int(b) if b else size - 1, size - 1)
            if start >= size:
                h.send_response(416)
                h.send_header("Content-Range", f"bytes */{size}")
                h.send_header("Content-Length", "0")
                return h.end_headers()
        cut = None
        if not probe:
            with self.lock:
                number, self.answers = self.answers, self.answers + 1
            if number in plan.get("dead", []):  # accepts the call and hangs up
                h.close_connection = True
                return None
            if ranged and number in plan.get("early_start", []):  # a cache that sends whole blocks
                start = start // 65536 * 65536 if start % 65536 else max(0, start - 65536)
            if ranged and plan.get("limit"):
                end = min(end, start + plan["limit"] - 1)
            cuts = plan.get("cuts", [])
            cut = cuts[number] if number < len(cuts) else plan.get("always_cut")
            if not ranged and "whole_cuts" in plan:  # the answers with the whole file have their own list
                with self.lock:
                    cut = plan["whole_cuts"][self.whole] if self.whole < len(plan["whole_cuts"]) else None
                    self.whole += 1
        h.send_response(206 if ranged else 200)
        for key, header in (("etag", "ETag"), ("modified", "Last-Modified")):
            if names.get(key):
                h.send_header(header, names[key])
        if ranged:
            h.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        proper = plan.get("proper") and not probe and cut is not None  # ends the answer properly although something is missing
        if proper:
            h.send_header("Connection", "close")
            h.close_connection = True
        else:
            h.send_header("Content-Length", str(end - start + 1))
        h.end_headers()
        body = memoryview(data)[start:end + 1]
        if cut is not None and cut < len(body):
            body, h.close_connection = body[:cut], True
        with self.lock:
            self.open += not probe
            self.most = max(self.most, self.open)
        try:
            for i in range(0, len(body), PIECE):
                if self.now == 0 and self.sent >= plan.get("change_at", float("inf")):
                    self.now = 1
                if version != self.now:  # the file has been replaced: all calls for the old one end
                    h.close_connection = True
                    return None
                h.wfile.write(body[i:i + PIECE])
                with self.lock:
                    self.sent += 0 if probe else len(body[i:i + PIECE])
                if not probe:
                    time.sleep(PIECE / plan["whole_speed" if not ranged and "whole_speed" in plan else "speed"])
        finally:
            with self.lock:
                self.open -= not probe
        return None
