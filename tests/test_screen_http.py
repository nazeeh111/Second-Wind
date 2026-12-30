"""Talk to the live HTTP handler over a connected pair without a listening port."""

import json
import socket
import threading
import unittest
from http.client import HTTPConnection
from types import SimpleNamespace

from secondwind.api import CONTENTS, STATIC, Workspace
from secondwind.partial import read_panel
from secondwind.screen import request
from secondwind.server import Handler

from .support import scratch
from .test_early import EXAMPLE


class LocalHandler(unittest.TestCase):
    def setUp(self):
        workspace = Workspace(scratch(self) / "notebook.db")
        self.addCleanup(workspace.close)
        self.server = SimpleNamespace(workspace=workspace, server_port=8745)

    def call(
        self, path, data=None, *, expected=200, host="127.0.0.1:8745", authorized=True
    ):
        reader, writer = socket.socketpair()
        reader.settimeout(25)
        writer.settimeout(25)
        client = HTTPConnection("127.0.0.1", 8745)
        client.sock = reader
        failures = []

        def respond():
            with writer:
                try:
                    Handler(writer, ("127.0.0.1", 5555), self.server)
                except BaseException as exc:  # noqa: BLE001 - relay all thread failures to the test
                    failures.append(exc)

        t = threading.Thread(target=respond, daemon=True)
        t.start()
        try:
            headers = {"Host": host, "Content-Type": "application/json"}
            if authorized:
                headers["X-Second-Wind"] = "1"
            client.request(
                "POST" if data else "GET",
                path,
                json.dumps(data).encode() if data else None,
                headers,
            )
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, path)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn(
                "worker-src 'self' blob:", response.headers["Content-Security-Policy"]
            )
            return json.loads(body) if path.startswith("/api/") else body
        finally:
            client.close()
            t.join(5)
            self.assertFalse(t.is_alive())
            self.assertFalse(failures, failures)

    def test_public_code_and_private_handshake(self):
        for path, name in CONTENTS.items():
            self.assertEqual(self.call(path), (STATIC / name).read_bytes())
        self.assertEqual(self.call("/api/state")["revision"], 0)
        posted = {"revision": 0, "file": "Signals.screen.csv", "text": EXAMPLE}
        self.call("/api/import", posted, authorized=False, expected=400)
        self.call("/api/state", host="remote.invalid", expected=403)
        self.assertEqual(self.call("/api/status")["revision"], 0)
        self.call("/api/import", posted)
        state = self.call("/api/state")
        self.assertEqual(state["ideas"][0]["status"], "waiting")
        self.assertEqual(state["revision"], 2)
        self.assertNotIn("B2,Cold", json.dumps(self.call("/api/state?space=examples")))
        table = read_panel(EXAMPLE)
        self.assertEqual(
            self.call("/api/screen-id", {"table": EXAMPLE, "history": True}),
            table.identity(history=True),
        )
        answer = request(table, [0]).replace("A7,,", "A7,48,")
        later = {"revision": 2, "file": "Signals.readings.csv", "text": answer}
        self.call("/api/import", {**later, "revision": 0}, expected=409)
        self.call("/api/import", later)
        new = self.call("/api/state")
        self.assertEqual(new["revision"], 4)
        self.assertEqual(new["ideas"][0]["status"], "passed")
        self.assertEqual(
            self.call("/api/import", {**later, "revision": 4})["added"], []
        )
        self.assertEqual(
            self.call("/api/state?through=2")["ideas"][0]["status"], "waiting"
        )
        self.assertNotIn("B2,Cold", self.call("/").decode())
