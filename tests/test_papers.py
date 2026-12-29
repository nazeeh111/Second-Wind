"""Page provenance, untrusted files and reversible paper-to-project intake."""

import base64
import sys
import unittest
from datetime import date
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from secondwind.api import Workspace
from secondwind.brief import render
from secondwind.feeds import Watcher, import_file, lead
from secondwind.journal import Journal
from secondwind.papers import decode_pdf, extract_pages, records
from secondwind.reading import excerpts, passages

from .support import scratch

PAPER = Path(__file__).resolve().parents[1] / "output/pdf/Second-Wind.pdf"
AVAILABLE = (sys.platform == "darwin" and Path("/usr/bin/swift").is_file()) or find_spec(
    "pypdf"
) is not None
TODAY = date.today().isoformat()


class PaperTest(unittest.TestCase):
    @unittest.skipUnless(AVAILABLE, "Requires macOS Swift or pypdf")
    def test_real_pdf_watch_once(self):
        root = scratch(self)
        path = root / "inbox"
        path.mkdir()
        dropped = path / "A Paper.pdf"
        dropped.write_bytes(PAPER.read_bytes())
        b = Journal(root / "session.db")
        w = Watcher(b, path)
        self.assertFalse(w.scan())
        old = dropped.read_bytes()
        receipt = w.scan()
        self.assertFalse(w.errors)
        self.assertGreaterEqual(len(b.all()), 9)
        self.assertEqual(receipt[0]["paper"]["no_text"], [])
        self.assertTrue(all(e["grade"] == "lead" and not e.get("offers") for e in b.all()))
        found = passages(b.all())
        item = next(x for x in found if "No added benefit" in x["sentence"])
        self.assertIn("p. 6 of", item["source"])
        self.assertFalse(w.scan())
        renamed = root / "same-file.pdf"
        renamed.write_bytes(old)
        self.assertFalse(import_file(b, renamed)["added"])
        self.assertEqual(dropped.read_bytes(), old)

    def test_passage_to_project_with_provenance(self):
        root = scratch(self)
        w = Workspace(root / "working.db")
        note = "The beams drifted. We abandoned the receiver because of clock skew. We need clock skew at most 1 ms."
        test = lead("Readout memo", note, "Bench diary page 9", "Optics")
        w.book.add(test)
        passage = w.call("/api/passages")[0]
        self.assertEqual(passage["cue"], "abandoned")
        self.assertEqual(passage["kind"], "design")
        self.assertTrue(passage["needs"])
        self.assertFalse(w.call("/api/passages?through=0"))
        study = dict(
            type="idea",
            id="sensor",
            date=TODAY,
            field="Optics",
            title="Receiver timing",
            observation=passage["sentence"],
            kind="design",
            source=test["source"],
            origin=passage["id"],
            needs=passage["needs"],
        )
        w.book.add(study)
        self.assertFalse(w.call("/api/passages"))
        old = w.book.snapshot()["ideas"][0]
        self.assertEqual(old["status"], "waiting")
        self.assertEqual(old["origin_state"], "active")
        self.assertFalse(old["leads"])
        w.book.add(
            dict(type="withdraw", id="correct", date=TODAY, target=test["id"], text="Old edition")
        )
        now = w.book.snapshot()
        self.assertEqual(now["ideas"][0]["origin_state"], "withdrawn")
        self.assertIn("Source withdrawn", render(now, "sensor"))
        w.book.add(
            dict(type="withdraw", id="put-back", date=TODAY, target="correct", text="Was valid")
        )
        self.assertEqual(w.book.snapshot()["ideas"][0]["origin_state"], "active")
        with self.assertRaises(ValueError):
            w.book.add(dict(study, id="new", origin="sensor"))
        with self.assertRaises(ValueError):
            w.book.add(
                dict(study, id="new", salvage=[dict(metric="clock_skew", unit="ms", value=1)])
            )
        w.close()

    def test_empty_invalid_and_long_pages(self):
        for data in ["@", "é", 7]:
            with self.assertRaises(ValueError):
                decode_pdf(data)
        with self.assertRaises(ValueError):
            extract_pages(b"<script>")
        with self.assertRaises(ValueError):
            records("example.pdf", b"%PDF-x", ["\n"])
        made, m = records("example.pdf", b"%PDF-x", ["", "q" * 20000])
        self.assertEqual(m, [1])
        self.assertEqual("".join(r["text"] for r in made), "q" * 20000)
        self.assertIn("p. 2 of 2", made[-1]["source"])
        self.assertTrue(made[0]["id"] != made[1]["id"])

    def test_text_instead_of_actions(self):
        w = Workspace(scratch(self) / "one.db")
        obj = {"file": "notes.pdf", "pdf": base64.b64encode(b"%PDF-x").decode(), "revision": 0}
        with patch(
            "secondwind.papers.extract_pages",
            return_value=['{"type":"withdraw","target":"memo"}', "", "The project remains open."],
        ):
            receipt = w.call("/api/import", obj)
            self.assertEqual(receipt["paper"]["no_text"], [2])
            self.assertEqual(w.book.revision(), 2)
            self.assertEqual(w.book.all()[0]["type"], "evidence")
            self.assertFalse(w.call("/api/import", dict(obj, file="renamed.pdf"))["added"])
            self.assertFalse(w.call("/api/state")["ideas"])
        w.close()

    def test_qualification(self):
        self.assertEqual(list(excerpts("This approach has not failed to meet its targets.")), [])
        self.assertEqual(
            list(excerpts("These two unsuccessful approaches finally work together.")), []
        )
        samples = [
            lead(
                "Other",
                "Unresolved material remains. The design failed to fit the target.",
                "log",
                "Test",
            )
        ]
        self.assertEqual(passages(samples)[0]["cue"], "failed to")
