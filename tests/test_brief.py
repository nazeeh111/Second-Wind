from unittest import TestCase

from secondwind.api import Workspace
from secondwind.brief import render

from .support import scratch
from .test_memory import goal, withdraw
from .test_sources import prepare


class BriefTest(TestCase):
    def test_sample_brief(self):
        w = Workspace(scratch(self) / "local.sqlite")
        note = w.call("/api/brief?space=examples&id=stars")
        self.assertIn("veritas-readout",note)
        self.assertNotIn("roof491",note)
        self.assertIn("roof491", w.call("/api/brief?space=examples&id=solar"))
        with self.assertRaises(ValueError):
            w.call("/api/brief?id=stars")
        w.close()

    def test_scope_and_dates(self):
        w = Workspace(scratch(self) / "mine.sqlite")
        project, paper, result = prepare()
        w.book.add([project, paper, result, dict(goal(), title="Unrelated memo")])
        now = render(w.book.snapshot(), project["id"])
        self.assertIn("250 MS/s", now)
        self.assertNotIn("Unrelated memo", now)
        self.assertIn("Reviewed from", now)
        self.assertNotIn("250 MS/s", render(w.book.snapshot(through=2), project["id"]))
        w.book.add(withdraw("undo", paper["id"]))
        self.assertNotIn("250 MS/s", render(w.book.snapshot(), project["id"]))
        w.close()

    def test_untrusted_markup(self):
        w = Workspace(scratch(self) / "private.sqlite")
        w.book.add(
            dict(
                goal(),
                observation="Point <a>\n![unsolicited](https://example.invalid/image)",
                title="Test",
            )
        )
        note = render(w.book.snapshot(), "memo")
        self.assertNotIn("![unsolicited]", note)
        self.assertNotIn("<a>", note)
        w.close()
