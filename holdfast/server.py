"""Single-user loopback review UI. The operator chooses and pins the reference."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from . import artifact, gate, model

WEB = Path(__file__).parent / "web"
STATIC = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def send(self, status, raw, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def fail(self, code, error):
        self.send(code, json.dumps(dict(error=error)).encode())

    def local(self):
        return self.headers.get_all("Host") == [self.server.host]

    def do_GET(self):
        if not self.local():
            return self.fail(403, "host")
        if self.path not in STATIC:
            return self.fail(404, "route")
        name, mime = STATIC[self.path]
        self.send(200, (WEB / name).read_bytes(), mime)

    def do_POST(self):
        if not self.local() or self.headers.get_all("Origin") != ["http://" + self.server.host]:
            return self.fail(403, "origin")
        if self.path != "/audit":
            return self.fail(404, "route")
        if self.headers.get_all("Content-Type") != ["application/octet-stream"]:
            return self.fail(415, "content.type")
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not lengths[0].isdigit() or len(lengths[0]) > 8 or not lengths[0].isascii()):
            return self.fail(400, "content.length")
        n = int(lengths[0])
        if n > artifact.LIMIT:
            return self.fail(413, "archive.size")
        blob = self.rfile.read(n)
        if len(blob) != n:
            return self.fail(400, "content.short")
        if not self.server.lock.acquire(blocking=False):
            return self.fail(429, "audit.busy")
        try:
            if blob in (b"demo-9", b"demo-1", b"demo-32") and self.headers.get("X-Example") == "1":
                blob = artifact.build(int(blob[5:]), 17, self.server.data).blob
            candidate = artifact.replay(blob, self.server.data)
            report = gate.compare(self.server.reference, candidate, self.server.data)
            self.send(200, artifact.encode(report))
        except ValueError as exc:
            self.fail(422, str(exc))
        finally:
            self.server.lock.release()


def create(reference, pin, port):
    data = model.dataset()
    verified = artifact.replay(reference, data, pin)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.host = "127.0.0.1:" + str(httpd.server_port)
    httpd.data = data
    httpd.reference = verified
    httpd.lock = threading.Lock()
    return httpd
