import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO, StringIO
from types import SimpleNamespace

from secondwind.api import Workspace, archive
from secondwind.desktop import communicate
from secondwind.feeds import Watcher, import_file, papers_daily, papers_xml
from secondwind.journal import Conflict, Journal
from secondwind.server import Handler

from .support import scratch
from .test_memory import N, X, goal, proof, withdraw


class IOTest(unittest.TestCase):
    def setUp(self):
        self.root = scratch(self)
        self.book = Journal(self.root / "local.sqlite3")

    def test_merge_out_of_order_receipts(self):
        folder = self.root / "inbox"
        folder.mkdir()
        w = Watcher(self.book, folder)
        w.scan()
        (folder / "a.json").write_text(json.dumps(withdraw("correction", "e")))
        (folder / "b.jsonl").write_text(json.dumps(goal(N)) + "\n" + json.dumps(proof("e", X)))
        self.assertEqual(w.scan(), [])
        commits = w.scan()
        self.assertEqual(len(commits), 1)
        self.assertEqual(commits[0]["changes"][0]["after"], "testable")
        self.assertIn("a.json", w.errors)
        next_ = w.scan()
        self.assertEqual(next_[0]["changes"][0]["after"], "waiting")
        self.assertEqual(w.errors, {})
        self.assertEqual(w.scan(), [])
        self.assertEqual(w.scan(force=True), [])
        self.assertEqual(self.book.revision(), 3)

    def test_malformed_batch_isolated_and_recovers(self):
        folder = self.root / "inbox"
        w = Watcher(self.book, folder)
        w.scan()
        path = folder / "a.jsonl"
        path.write_text(json.dumps(goal(N)) + "\n{")
        (folder / "z.md").write_text("# Clocks\nShared timing pulses across a telescope array.")
        result = w.scan(force=True)
        self.assertIn("a.jsonl", w.errors)
        self.assertEqual(len(result), 1)
        self.assertEqual(self.book.all()[0]["grade"], "lead")
        self.assertEqual(w.scan(force=True), [])
        path.write_text(json.dumps(goal(N)))
        self.assertEqual(len(w.scan(force=True)), 1)
        self.assertEqual(w.errors, {})
        self.assertEqual(self.book.revision(), 2)

    def test_atom_rss_and_public_feed(self):
        atom = """<feed xmlns="http://www.w3.org/2005/Atom">
         <entry><title>Fibre time transfer</title><summary>Common timing &amp; phase for arrays</summary>
         <link rel="alternate" href="https://arxiv.org/abs/1703.09479"/>
         <category term="astro-ph.IM"/><published>2017-03-28T12:00:00Z</published>
         <updated>2017-07-07T12:00:00Z</updated></entry></feed>"""
        rss = """<rss><channel><item><title>Clock test</title><description>Read this</description>
         <link>https://example.org/a</link><pubDate>Fri, 07 Jul 2017 12:00:00 GMT</pubDate></item></channel></rss>"""
        self.assertEqual(papers_xml(atom)[0]["date"], "2017-07-07")
        self.assertEqual(papers_xml(rss)[0]["date"], "2017-07-07")
        self.assertEqual(papers_xml(atom)[0]["field"], "astro-ph.IM")
        self.assertEqual(len(self.book.add(papers_xml(rss) + papers_xml(atom))["added"]), 2)
        self.assertEqual(self.book.add(papers_xml(atom))["added"], [])
        with self.assertRaises(ValueError):
            papers_xml("<!DOCTYPE feed><feed/>")
        with self.assertRaises(ValueError):
            papers_xml("<html/>")
        with self.assertRaises(ValueError):
            papers_daily('{"not":"a feed"}')

    def test_export_recovery(self):
        w = Workspace(self.root / "n.sqlite3")
        events = w.demo.all()
        package = archive(events)
        target = self.root / "export.json"
        target.write_text(json.dumps(package))
        self.assertEqual(len(import_file(self.book, target)["added"]), len(events))
        self.assertEqual(self.book.snapshot()["ideas"], w.demo.snapshot()["ideas"])
        self.assertFalse(import_file(self.book, target)["added"])
        package["events"][0]["title"] = "Changed"
        target.write_text(json.dumps(package))
        with self.assertRaises(ValueError):
            import_file(self.book, target)

    def test_parallel_writers(self):
        def try_write(i):
            try:
                self.book.add(proof("id" + str(i), X), expected=0)
                return True
            except Conflict:
                return False

        with ThreadPoolExecutor(2) as workers:
            self.assertEqual(sum(workers.map(try_write, range(2))), 1)
        self.assertEqual(self.book.revision(), 1)

    def test_desktop_pipe(self):
        requests = [
            {"url": "document"},
            {"url": "/api/status"},
            {"url": "/api/append", "body": {"events": [goal(N)], "revision": 0}},
            {"url": "/api/append", "body": {"events": [proof("e", X)], "revision": 1}},
            {"url": "/api/state"},
            {"url": "/api/no-such-route"},
        ]
        out = StringIO()
        communicate(self.root, StringIO("".join(json.dumps(r) + "\n" for r in requests)), out)
        received = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertIn("Second Wind", received[0]["value"])
        self.assertEqual(received[1]["value"]["revision"], 0)
        self.assertEqual(received[4]["value"]["ideas"][0]["status"], "testable")
        self.assertIn("error", received[5])

    def test_raw_http(self):
        server = SimpleNamespace(workspace=Workspace(self.root / "web.sqlite3"), server_port=8770)

        class Wire:
            def __init__(self, data):
                self.data = BytesIO(data)
                self.response = bytearray()

            def makefile(self, *_):
                return self.data

            def sendall(self, data):
                self.response.extend(data)

        def send(path, body=None, host="127.0.0.1:8770", origin=None, token=True):
            data = json.dumps(body).encode() if body is not None else b""
            command = "POST" if body is not None else "GET"
            headers = [
                f"{command} {path} HTTP/1.0",
                f"Host: {host}",
                f"Content-Length: {len(data)}",
                "Content-Type: application/json",
            ]
            if origin:
                headers.append("Origin: " + origin)
            if token:
                headers.append("X-Second-Wind: 1")
            w = Wire(("\r\n".join(headers) + "\r\n\r\n").encode() + data)
            Handler(w, ("127.0.0.1", 345), server)
            head, body = bytes(w.response).split(b"\r\n\r\n", 1)
            return int(head.split()[1]), body

        self.assertEqual(send("/")[0], 200)
        self.assertEqual(send("/../inputs/roles.tsv")[0], 404)
        self.assertEqual(send("/api/state", host="example.org")[0], 403)
        self.assertEqual(send("/api/state", origin="https://example.org")[0], 403)
        self.assertEqual(send("/api/append", {}, token=False)[0], 400)
        self.assertEqual(send("/api/append", {"revision": 0, "events": [goal(N)]})[0], 200)
        self.assertEqual(send("/api/append", {"revision": 0, "events": [proof("a", X)]})[0], 409)
        self.assertEqual(json.loads(send("/api/download")[1])["events"], [goal(N)])
        self.assertEqual(json.loads(send("/api/state?space=private")[1])["revision"], 1)
        self.assertEqual(json.loads(send("/api/state?through=0")[1])["history"], [])


if __name__ == "__main__":
    unittest.main()
