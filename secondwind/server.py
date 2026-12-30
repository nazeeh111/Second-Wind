"""Loopback-only web option. No remote client or arbitrary file serving."""

import mimetypes
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .api import CONTENTS, STATIC, Workspace
from .feeds import MAX_FILE
from .journal import Conflict, canonical
from .schema import check, loads


class Workbench(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, path, port, folder=None, feeds=(), timings=None):
        super().__init__(("127.0.0.1", port), Handler)
        try:
            self.workspace = Workspace(path, folder, feeds, timings)
        except BaseException:
            self.server_close()
            raise


class Handler(BaseHTTPRequestHandler):
    server_version = "SecondWind"

    def log_message(self, *args):
        pass

    def send(
        self, status, data, mime="application/json; charset=utf-8", download=False
    ):
        payload = data if isinstance(data, bytes) else canonical(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'; worker-src 'self' blob:; img-src 'self' data:; style-src 'self' 'unsafe-inline'",
        )
        if download:
            self.send_header(
                "Content-Disposition", 'attachment; filename="second-wind.json"'
            )
        self.end_headers()
        self.wfile.write(payload)

    def route(self, post=False):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}") or (
            self.headers.get("Origin") not in (None, "http://" + host)
        ):
            return self.send(
                403, {"error": "Open the local address printed by Second Wind."}
            )
        path = urlsplit(self.path).path
        if not post and path in CONTENTS:
            asset = STATIC / CONTENTS[path]
            mime = mimetypes.guess_type(str(asset))[0] or "application/octet-stream"
            return self.send(200, asset.read_bytes(), mime)
        obj = None
        if post:
            check(
                self.headers.get("X-Second-Wind") == "1"
                and self.headers.get_content_type() == "application/json",
                "Use the Second Wind JSON interface.",
            )
            size = int(self.headers.get("Content-Length", "0"))
            check(
                0 < size <= 4 * ((MAX_FILE + 2) // 3) + 65536,
                "Payload size out of range.",
            )
            obj = loads(self.rfile.read(size).decode())
            check(isinstance(obj, dict), "Expected an object.")
        self.send(
            200,
            self.server.workspace.call(self.path, obj),
            download=path == "/api/download",
        )

    def respond(self, write):
        try:
            self.route(write)
        except Conflict as exc:
            self.send(409, {"error": str(exc)})
        except (
            KeyError,
            ValueError,
            UnicodeError,
            TypeError,
            OverflowError,
            RecursionError,
        ) as exc:
            self.send(400, {"error": str(exc) or "Invalid record."})
        except LookupError as exc:
            self.send(404, {"error": str(exc)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.send(
                500,
                {
                    "error": "Could not finish the request. Check the notebook before retrying."
                },
            )
            print(type(exc).__name__, str(exc), flush=True)

    def do_GET(self):
        self.respond(False)

    def do_POST(self):
        self.respond(True)


def serve(path, port, folder=None, feeds=(), launch=False, timings=None):
    with Workbench(path, port, folder, feeds, timings) as http:
        http.workspace.start()
        address = f"http://127.0.0.1:{http.server_port}/"
        print(f"Second Wind is running at {address}  ·  Ctrl-C to stop", flush=True)
        if launch:
            webbrowser.open(address)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            http.workspace.close()
