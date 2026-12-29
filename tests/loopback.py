"""Optional, short-lived IPv4 loopback check of the web edition with a new journal."""

import json
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from secondwind.server import Workbench

from .support import scratch

DATA = Path(__file__).resolve().parents[1] / "examples"


class LocalWebTest(unittest.TestCase):
    def test_browser_transport(self):
        folder = scratch(self)
        with Workbench(folder / "private.sqlite3", 0) as server:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            server.timeout = 2
            address = server.server_address

            def call(route, body=None):
                payload = None if body is None else json.dumps(body).encode()
                headers = {"Content-Type": "application/json", "X-Second-Wind": "1"}
                c = HTTPConnection(*address, timeout=12)
                job = threading.Thread(target=server.handle_request, daemon=True)
                job.start()
                try:
                    c.request("GET" if body is None else "POST", route, payload, headers)
                    res = c.getresponse()
                    raw = res.read()
                    self.assertEqual(res.status, 200, route)
                    return json.loads(raw) if route.startswith("/api/") else raw
                finally:
                    c.close()
                    job.join(timeout=3)
                    self.assertFalse(job.is_alive())

            try:
                self.assertIn(b"Second Wind", call("/"))
                for asset in (
                    "/app.js",
                    "/style.css",
                    "/sky.js",
                    "/policy.js",
                    "/mark.svg",
                    "/Geist.ttf",
                ):
                    self.assertTrue(call(asset))
                self.assertEqual(call("/api/state")["revision"], 0)
                sample = call("/api/state?space=examples")
                self.assertTrue(any(r["idea"]["id"] == "stars" for r in sample["ideas"]))
                for revision, f in enumerate(("readout.wind.md", "readout.ris")):
                    value = call(
                        "/api/import", dict(revision=revision, file=f, text=(DATA / f).read_text())
                    )
                    self.assertEqual(value["revision"], revision + 1)
                self.assertEqual(call("/api/download")["events"][0]["id"], "stellar-readout")
                self.assertEqual(call("/api/state")["ideas"][0]["status"], "waiting")
                self.assertEqual(call("/api/agenda")["eligible"], 1)
                self.assertIn("priorities", call("/api/examples"))
            finally:
                server.workspace.close()


if __name__ == "__main__":
    unittest.main()
