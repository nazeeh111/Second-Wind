"""Keep calibration and follow-up claims independent, including on replay."""

import copy
import unittest
from unittest.mock import patch

from secondwind.brief import render
from secondwind.early import Problem
from secondwind.feeds import Watcher
from secondwind.journal import Conflict, Journal
from secondwind.replication import filename
from secondwind.screen_watch import record

from .support import scratch
from .test_early import EXAMPLE
from .test_followthrough import LATER


class ReplicationTests(unittest.TestCase):
    def setUp(self):
        self.folder = scratch(self)
        self.book = Journal(self.folder / "checks.db")
        self.start = EXAMPLE.replace("25..55", "48")
        self.label = "Frost test.screen.csv"
        self.key = record(self.book, self.label, self.start)["idea"]
        self.src = self.book.all()[1]
        self.target = self.book.snapshot()["ideas"][0]["followup_filename"]
        self.assertEqual(self.target, filename(self.src["screen"]))

    def test_freeze_after_new_measurements_and_reversal(self):
        before = self.book.revision()
        with patch.object(Problem, "solve", side_effect=AssertionError):
            change = record(self.book, self.target, LATER)
            self.assertFalse(record(self.book, self.target, LATER)["added"])
        alert = next(v for v in change["changes"] if v["id"] == self.key)
        self.assertEqual(alert["followup"], "Later check missed a limit")
        state = self.book.snapshot()
        original = state["ideas"][0]
        self.assertEqual(original["status"], "passed")
        self.assertTrue(original["replications"][0]["current"])
        self.assertFalse(original["replications"][0]["passed"])
        self.assertEqual(
            self.book.snapshot(through=before)["ideas"][0]["replications"], []
        )
        report = render(state, self.key)
        self.assertIn("unchanged recipe missed", report)
        self.assertNotIn("B8,Warm", report)
        record(self.book, self.label, self.start.replace("11..13", "12"))
        current = self.book.snapshot()["ideas"][0]
        self.assertFalse(current["replications"][0]["current"])
        self.assertNotEqual(current["followup_filename"], self.target)
        self.assertFalse(record(self.book, self.target, LATER)["added"])
        self.book.add(
            {
                "type": "withdraw",
                "id": "w1",
                "date": self.src["date"],
                "text": "Change of instrument.",
                "target": self.src["id"],
            }
        )
        self.assertFalse(self.book.snapshot()["ideas"][0]["replications"])
        with self.assertRaises(ValueError):
            record(self.book, self.target, LATER)
        self.book.add(
            {
                "type": "withdraw",
                "id": "w2",
                "date": self.src["date"],
                "text": "Calibration confirmed.",
                "target": "w1",
            }
        )
        self.assertEqual(len(self.book.snapshot()["ideas"][0]["replications"]), 1)

    def test_ordered_arrival_forgery_and_filenames(self):
        for label in (
            "Frost test.later.csv",
            self.target.replace("Frost", "Wrong"),
            "Frost test." + "0" * 32 + ".later.csv",
        ):
            with self.assertRaises(ValueError):
                record(self.book, label, LATER)
        with self.assertRaises(Conflict):
            record(self.book, self.target, LATER, 0)
        self.assertEqual(self.book.revision(), 3)
        with self.assertRaisesRegex(ValueError, "different IDs"):
            record(self.book, self.target, LATER.replace("B8", "B2"))
        updated = record(self.book, self.target, LATER.replace("54,49", "51,49"))
        self.assertTrue(self.book.snapshot()["ideas"][0]["replications"][0]["passed"])
        self.assertEqual(len(updated["added"]), 1)
        rows = self.book.all()
        copybook = Journal(self.folder / "copy.db")
        for key in ("text", "value", "target"):
            broken = copy.deepcopy(rows)
            if key == "text":
                broken[-1]["text"] = "Unrelated statement"
            if key == "value":
                broken[-1]["offers"][0]["value"] = 0
            if key == "target":
                broken[-1]["replication"]["parent"] = "unrelated"
            with self.assertRaises(ValueError):
                copybook.add(broken, imported=True)
            self.assertEqual(copybook.revision(), 0)
        copybook.add(rows, imported=True)
        self.assertEqual(self.book.all(), copybook.all())

    def test_watcher_takes_check_after_recipe(self):
        queue = self.folder / "incoming"
        queue.mkdir()
        # Both tables arrive in the same scan, sorted the opposite way by name.
        (queue / self.target).write_text(LATER)
        (queue / self.label).write_text(self.start)
        book = Journal(self.folder / "watched.db")
        reader = Watcher(book, queue)
        self.assertEqual(reader.scan(), [])
        self.assertEqual(len(reader.scan()), 2, reader.errors)
        self.assertFalse(reader.errors)
        self.assertEqual(book.revision(), 4)
        self.assertEqual(reader.scan(force=True), [])
        self.assertFalse(reader.errors)
        record_id = book.all()[-1]["id"]
        book.add(
            {
                "type": "challenge",
                "date": self.src["date"],
                "target": record_id,
                "id": "c1",
                "text": "Wrong case labels",
                "source": "Inspection",
            }
        )
        self.assertEqual(book.snapshot()["ideas"][0]["replications"], [])
