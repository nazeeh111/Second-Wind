"""Researcher workflows around the locked partial-measurement engine."""

import copy
import json
import unittest
from datetime import UTC, datetime
from unittest.mock import patch

from secondwind.__main__ import cli
from secondwind.api import Workspace, archive
from secondwind.brief import render
from secondwind.feeds import Watcher, parse_file
from secondwind.journal import Conflict, Journal
from secondwind.partial import read_panel
from secondwind.quality import warnings
from secondwind.schema import validate
from secondwind.screen import answer, request, screen
from secondwind.screen_watch import record

from .support import scratch

SMALL = "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13\n"


class Measurement(unittest.TestCase):
    def setUp(self):
        self.root = scratch(self)
        self.db = self.root / "notebook.sqlite3"
        self.source = self.root / "Bench.screen.csv"
        self.reply = self.root / "Bench.readings.csv"
        self.panel = read_panel(SMALL)

    def test_prepare_resolve_and_independently_recheck(self):
        self.source.write_text(SMALL)
        memo = self.root / "original.proof.json"
        result = cli(
            ["screen", str(self.source), "--ask", str(self.reply), "--proof", str(memo)]
        )
        self.assertEqual(result["state"], "open")
        self.assertEqual(
            result["first_reading"]["guarantees"],
            {"from": "39", "through": "49", "kind": "range"},
        )
        self.assertEqual(result["first_reading"]["not_excluded"]["from"], "29")
        self.assertEqual(result["first_reading"]["not_excluded"]["through"], "51")
        self.assertEqual(result["minimum_further_effort"]["pass"]["cost"], 1)
        self.assertEqual(
            self.reply.read_text(),
            "id,Laser,panel\nA7,," + self.panel.identity(history=True) + "\n",
        )
        with patch("secondwind.screen.decide", side_effect=AssertionError):
            self.assertEqual(
                cli(["screen", str(self.source), "--verify", str(memo)])["verified"],
                "open",
            )
        self.reply.write_text(self.reply.read_text().replace("A7,,", "A7,48,"))
        fixed = self.root / "next.screen.csv"
        end = self.root / "next.proof.json"
        final = cli(
            [
                "screen",
                str(self.source),
                "--answers",
                str(self.reply),
                "--save",
                str(fixed),
                "--proof",
                str(end),
            ]
        )
        self.assertEqual(final["state"], "reopened")
        self.assertEqual(final["remaining"], 1)
        self.assertEqual([x["fraction"] for x in final["recipe"]], ["1/2", "1/2"])
        self.assertEqual([x["worst_mean"] for x in final["groups"]], ["1", "1/2"])
        self.assertEqual(
            cli(["screen", str(fixed), "--verify", str(end)])["verified"], "reopened"
        )
        with self.assertRaises(ValueError):
            cli(["screen", str(fixed), "--verify", str(memo)])
        self.assertEqual(self.source.read_text(), SMALL)
        self.assertFalse(self.db.exists())

    def test_output_safety_and_ask_override(self):
        self.source.write_text(SMALL)
        hold = self.root / "reserved.json"
        hold.write_text("retain")
        for argv in (
            ["--save", str(self.source)],
            ["--proof", str(hold)],
            ["--ask", str(self.reply), "--proof", str(hold)],
            ["--proof", str(self.reply), "--save", str(self.reply)],
            ["--case", "Z"],
            ["--batch", "0"],
        ):
            with self.assertRaises(ValueError):
                cli(["screen", str(self.source), *argv])
        self.assertFalse(self.reply.exists())
        self.assertEqual(hold.read_text(), "retain")
        other = cli(
            [
                "screen",
                str(self.source),
                "--case",
                "B2",
                "--batch",
                "2",
                "--ask",
                str(self.reply),
            ]
        )
        self.assertEqual([i["id"] for i in other["next"]], ["B2", "A7"])
        self.assertEqual(other["first_reading"]["id"], "B2")
        self.assertEqual(self.source.read_text(), SMALL)
        with self.assertRaises(ValueError):
            cli(["screen", str(self.source), "--ask", str(self.reply)])
        self.assertEqual(self.reply.read_text(), request(self.panel, [1, 0]))

    def test_panel_method_name_keeps_headers_distinct(self):
        t = read_panel(SMALL.replace("Laser", "Panel"))
        req = request(t, [0])
        self.assertTrue(req.startswith("id,Panel,panel_code\n"))
        self.assertEqual(
            answer(t, req.replace("A7,,", "A7,48,"), bound=True).rows[0].text(), "48"
        )

    def test_forged_archive_outcome_cannot_disagree_with_proof(self):
        first = Journal(self.db)
        record(first, self.source.name, SMALL.replace("25..55", "48"))
        events = first.all()
        events[-1]["verdict"] = "fail"
        events[-1]["observed"][0]["value"] = 0
        other = Journal(self.root / "other.db")
        with self.assertRaisesRegex(ValueError, "verified panel decision"):
            other.add(events, imported=True)
        self.assertEqual(other.revision(), 0)
        events[0]["source"] = "Edited"
        with self.assertRaisesRegex(ValueError, "setup changed"):
            other.add(events[:-1], imported=True)
        self.assertEqual(other.revision(), 0)

    def test_handoff_joins_on_keys_not_position(self):
        req = request(self.panel, [1, 0])
        response = req.replace("A7,,", "A7,50,").replace("B2,,", "B2,11.5,")
        filled = answer(self.panel, response, bound=True)
        self.assertEqual([r.text() for r in filled.rows], ["50", "11.5"])
        self.assertEqual(filled, answer(self.panel, "id,Laser\nB2,11.5\nA7,50"))
        self.assertEqual(screen(filled)[0]["state"], "reopened")
        for invalid in (
            req,
            response.replace("B2", "A7"),
            response.replace("B2", "C3"),
            response.replace("A7,50,", "A7,50,f"),
            response.replace("Laser", "Other"),
            response.replace("B2,11.5", "B2,9"),
            "id,Laser\nB2,12",
        ):
            with self.assertRaises(ValueError):
                answer(self.panel, invalid, bound=True)
        self.assertEqual(self.panel.csv(), SMALL)

    def test_already_competitor_and_limit(self):
        earlier = read_panel("id,actual,reference,One,New\nk,2,3,3,?\n")
        output, proof, ask = screen(earlier)
        self.assertEqual(output["state"], "already")
        self.assertIsNone(ask)
        self.assertEqual(proof["state"], "already")
        blocked = read_panel("id,actual,reference,One,New\nk,2,3,5,4..6\n")
        self.assertEqual(screen(blocked)[0]["state"], "blocked")
        self.assertEqual(screen(self.panel, window=False)[0]["state"], "open")
        self.assertNotIn("question", screen(self.panel, window=False)[1])

    def test_near_constant_duplicate_and_leakage_advisories(self):
        rows = ["id,target,budget,Tiny,Copy,Risky,Test"]
        for n in range(100):
            x = "12.000001" if n == 2 else "9" if n == 0 else "12"
            rows.append(f"r{n},{n},0,{x},{x},{n},?")
        messages = warnings(read_panel("\n".join(rows)))
        self.assertEqual(len(messages), 3)
        self.assertIn("Tiny spans only 0 across the middle 98 of 100", messages[0])
        self.assertIn("matches Tiny", messages[1])
        self.assertIn("matches the observations", messages[2])
        self.assertFalse(warnings(self.panel))

    def test_inbox_rechecks_orders_and_narrows_only(self):
        inbox = self.root / "inbox"
        inbox.mkdir()
        source = inbox / self.source.name
        received = inbox / self.reply.name
        book = Journal(self.db)
        monitor = Watcher(book, inbox)
        received.write_text(request(self.panel, [0]).replace("A7,,", "A7,30..50,"))
        source.write_text(SMALL)
        self.assertEqual(monitor.scan(), [])
        changes = monitor.scan()
        self.assertEqual(len(changes), 2, monitor.errors)
        self.assertFalse(monitor.errors)
        row = book.snapshot()["ideas"][0]
        key = row["idea"]["id"]
        self.assertEqual(row["status"], "waiting")
        original = book.snapshot(through=2)
        self.assertNotEqual(original["ideas"][0]["screen_id"], row["screen_id"])
        self.assertIn("From 39 to 49", render(original, key))
        self.assertEqual(monitor.scan(force=True), [])
        self.assertFalse(monitor.errors)
        received.write_text(request(self.panel, [0]).replace("A7,,", "A7,48,"))
        result = monitor.scan(force=True)
        self.assertEqual(len(result), 1, monitor.errors)
        self.assertEqual(len(result[0]["added"]), 2)
        active = book.snapshot()
        self.assertEqual(active["ideas"][0]["status"], "passed")
        self.assertIn("1/2", render(active, key))
        self.assertNotIn("B2,Cold", render(active, key))
        self.assertEqual(book.revision(), 5)
        received.write_text(request(self.panel, [0]).replace("A7,,", "A7,53,"))
        self.assertEqual(monitor.scan(force=True), [])
        self.assertIn(received.name, monitor.errors)
        self.assertEqual(book.revision(), 5)
        self.assertEqual(book.snapshot(through=2)["ideas"][0]["status"], "waiting")

    def test_notebook_archive_replay_and_tampering(self):
        w = Workspace(self.db)
        self.addCleanup(w.close)
        entry = {"revision": 0, "file": self.source.name, "text": SMALL}
        with self.assertRaises(ValueError):
            w.call("/api/import?space=examples", entry)
        for history in (False, True):
            self.assertEqual(
                w.call("/api/screen-id", {"table": SMALL, "history": history}),
                self.panel.identity(history=history),
            )
        w.call("/api/import", entry)
        with self.assertRaises(Conflict):
            w.call("/api/import", {**entry, "text": SMALL.replace("25..55", "48")})
        self.assertEqual(w.book.revision(), 2)
        w.call(
            "/api/import",
            {
                "revision": 2,
                "file": self.reply.name,
                "text": request(self.panel, [0]).replace("A7,,", "A7,53,"),
            },
        )
        self.assertEqual(w.call("/api/state")["ideas"][0]["status"], "failed")
        payload = json.dumps(archive(w.book.all()))
        self.assertIn("B2,Cold", payload)  # Private notebook backups include the panel.
        restored = Journal(self.root / "copy.db")
        restored.add(parse_file(self.root / "archive.json", payload), imported=True)
        self.assertEqual(restored.all(), w.book.all())
        self.assertEqual(restored.snapshot()["ideas"][0]["status"], "failed")
        for field in ("proof", "table", "offers", "name"):
            event = copy.deepcopy(restored.all()[1])
            if field == "proof":
                event["screen"]["proof"]["state"] = "blocked"
            if field == "table":
                event["screen"]["table"] = SMALL.replace("54", "55")
            if field == "offers":
                del event["offers"]
            if field == "name":
                event["screen"]["name"] = "Renamed"
            with self.assertRaises(ValueError):
                validate(event)

    def test_declared_setup_is_frozen_and_withdrawal_is_respected(self):
        book = Journal(self.db)
        base = record(book, self.source.name, SMALL)
        for change in (
            SMALL.replace("54", "55"),
            SMALL.replace("B2", "B5"),
            SMALL.replace("25..55", "20..55"),
            SMALL.replace("50,1", "50,2"),
        ):
            with self.assertRaises(ValueError):
                record(book, self.source.name, change)
        record(book, self.source.name, SMALL.replace("25..55", "48"))
        settled = book.snapshot()["ideas"][0]
        self.assertEqual(settled["status"], "passed")
        book.add(
            {
                "type": "withdraw",
                "date": datetime.now(UTC).astimezone().date().isoformat(),
                "id": "remove-answer",
                "target": settled["screen_id"],
                "text": "Wrong calibration.",
            }
        )
        self.assertEqual(book.snapshot()["ideas"][0]["status"], "waiting")
        book.add(
            {
                "type": "withdraw",
                "date": datetime.now(UTC).astimezone().date().isoformat(),
                "id": "remove-study",
                "target": base["idea"],
                "text": "No longer active.",
            }
        )
        with self.assertRaises(ValueError):
            record(book, self.source.name, SMALL.replace("25..55", "38"))
