"""Functional tests of exact combinations, stored rejections and later validation."""

import copy
import json
import random
import unittest
from fractions import Fraction

from secondwind.__main__ import cli
from secondwind.api import Workspace, archive
from secondwind.feeds import Watcher, parse_file
from secondwind.journal import Journal
from secondwind.library import game, margins, solve_library
from secondwind.minimum import minimum_team, replay_proof
from secondwind.panels import analyze, fit, holdout, parse, read, record, verify
from secondwind.partners import FailureMemory, Group

from .support import scratch

FIRST = "id,group,observed,budget,A,B\na,cold,10,0.1,11,10\nb,warm,10,0.1,10,11"
LOCKED = "id,group,observed,budget,A,B,C\na,cold,10,0.1,11,10,11\nb,warm,10,0.1,10,11,11"
NEXT = "id,group,observed,budget,A,B,C,D\na,cold,10,0.1,11,10,11,9\nb,warm,10,0.1,10,11,11,9"
LATER = "id,group,observed,budget,D,B,A,C\nc,cold,5,0.1,4,5,6,6\nd,warm,5,0.1,4,6,5,6"


class BoundsTest(unittest.TestCase):
    def test_points_and_intersections(self):
        x = FailureMemory(("initial", "later"), (Group("A", 0, ((1,), (-2,))),))
        point = x.solve(0, 1)
        self.assertEqual((point.midpoint, point.width), (Fraction(2, 3), 0))
        self.assertEqual(x.search()[0].midpoint, point.midpoint)
        panel = parse(FIRST)
        failure = FailureMemory(panel.methods, panel.groups).solve(0, 1)
        self.assertFalse(failure.feasible)
        self.assertEqual(failure.evaluated, 0)
        self.assertEqual(len(failure.region.witnesses()), 2)

    def test_two_distinct_exact_solvers(self):
        rng = random.Random(440)
        for _ in range(175):
            g = tuple(
                Group(
                    str(k),
                    rng.randint(0, 36),
                    tuple(tuple(rng.randint(-7, 7) for _ in range(7)) for _ in range(2)),
                )
                for k in range(3)
            )
            interval = FailureMemory(("new", "old"), g).solve(0, 1)
            outcome = solve_library(g)
            self.assertEqual(interval.feasible, outcome.status == "feasible")
            if interval.feasible:
                self.assertGreaterEqual(min(margins(g, outcome.weights)), 0)
            else:
                self.assertGreater(min(outcome.challenge.scores(g)), 0)

    def test_dual_matches_primal(self):
        rng = random.Random(5404)
        for _ in range(250):
            height, width = rng.randint(1, 12), rng.randint(1, 8)
            matrix = [[rng.randint(-40, 67) for _ in range(width)] for _ in range(height)]
            first, other = game(matrix)

            def value(items, weights):
                return Fraction(
                    sum(x * y for x, y in zip(items, weights, strict=True)), sum(weights)
                )

            self.assertEqual(
                max(value(r, first) for r in matrix),
                min(value(c, other) for c in zip(*matrix, strict=True)),
            )

    def test_every_member_necessary(self):
        # Each coordinate fixes a different share to 1/n.
        for n in (2, 3, 4, 5, 6):
            g = tuple(
                Group(str(i), 0, tuple(((n if i == j else 0) - 1,) for j in range(n)))
                for i in range(n)
            )
            answer = minimum_team(g)
            self.assertEqual(answer.members, tuple(range(n)))
            proof = answer.record()
            self.assertEqual(replay_proof(g, proof)["minimum"], n)
            with self.assertRaises(ValueError):
                replay_proof(g, {**proof, "blocked": []})

    def test_no_verdict_on_budget_exhaustion(self):
        g = parse(FIRST).groups
        self.assertEqual(solve_library(g, max_rounds=0).status, "undecided")
        self.assertEqual(solve_library(g, pivot_limit=0).status, "undecided")
        self.assertEqual(minimum_team(g, max_tests=0).finding.status, "undecided")
        with self.assertRaises(ValueError):
            replay_proof(g, minimum_team(g, max_tests=0).record())


class PanelsTest(unittest.TestCase):
    def setUp(self):
        self.root = scratch(self)
        self.filename = "fixture.partners.csv"
        self.db = self.root / "book.db"
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()

    def test_monitor_an_arrival_and_reversal(self):
        path = self.inbox / self.filename
        book = Journal(self.db)
        watcher = Watcher(book, self.inbox)
        for src, expected, n in (
            (FIRST, "failed", 3),
            (LOCKED, "failed", 5),
            (NEXT, "passed", 7),
        ):
            path.write_text(src)
            self.assertEqual(watcher.scan(), [])
            self.assertTrue(watcher.scan())
            self.assertFalse(watcher.errors)
            self.assertEqual(book.revision(), n)
            self.assertEqual(book.snapshot()["ideas"][0]["status"], expected)
            self.assertEqual(Watcher(book, self.inbox).scan(force=True), [])
        self.assertIn("No additional search", book.all()[4]["text"])
        self.assertIn("at least", book.all()[6]["text"])
        self.assertEqual(book.snapshot(through=3)["ideas"][0]["status"], "failed")
        latest = book.all()[-2]
        book.add(
            {
                "type": "withdraw",
                "target": latest["id"],
                "date": latest["date"],
                "text": "Corrected estimate",
                "id": "remove",
            }
        )
        self.assertEqual(book.snapshot()["ideas"][0]["status"], "failed")
        self.assertFalse(watcher.scan(force=True))
        self.assertEqual(book.revision(), 8)

    def test_reject_changes_to_history(self):
        _, memo = fit(parse(FIRST))
        for t in (
            NEXT.replace("11,10", "12,10"),
            NEXT.replace("a,cold", "p,cold"),
            NEXT.replace("cold", "other"),
            NEXT.replace("0.1", "0.2"),
            NEXT.replace("budget", "reference"),
            NEXT.replace("A,B", "B,A"),
        ):
            with self.assertRaisesRegex(ValueError, "Earlier identities"):
                fit(parse(t), memo)

    def test_cli_prior_and_later(self):
        path = self.root / self.filename
        later = self.root / "check.csv"
        later.write_text(LATER)
        path.write_text(FIRST)
        saved = self.root / "receipt.json"
        d = cli(["partners", str(path), "--save", str(saved)])
        self.assertEqual(d["status"], "blocked")
        original = read(saved)
        with self.assertRaises(FileExistsError):
            analyze(path, save=saved)
        self.assertEqual(read(saved), original)
        path.write_text(LOCKED)
        blocked = analyze(path, saved)
        self.assertEqual(blocked["searches"], 0)
        self.assertTrue(blocked["update"]["excluded"])
        path.write_text(NEXT)
        yes = analyze(path, saved, later)
        self.assertTrue(yes["later"]["pass"])
        self.assertFalse(yes["later"]["passing_members"])
        self.assertEqual(yes["minimum"], 2)
        self.assertFalse(self.db.exists())

    def test_duplicate_bad_columns_no_change(self):
        book = Journal(self.db)
        for s in (
            FIRST.replace("A,B", "A,A"),
            FIRST.replace("b,warm", "a,warm"),
            FIRST.replace("0.1", "-1"),
            FIRST.replace(",11", ",NaN"),
            FIRST.replace("0.1", "0.0000001"),
            FIRST.replace(",11", ",1e3"),
            FIRST + ",",
            FIRST.replace("cold", "<i>"),
            FIRST.replace("a,cold", "=x,cold"),
        ):
            with self.assertRaises(ValueError):
                record(book, self.filename, s)
        self.assertEqual(book.revision(), 0)

    def test_out_of_sample_and_same_values(self):
        single = FIRST.replace("0.1", "1")
        s, _ = fit(parse(single))
        self.assertEqual(s["minimum"], 1)
        base = parse(NEXT)
        _, memo = fit(base)
        self.assertFalse(holdout(base, memo, parse(LATER.replace(",4,", ",8,")))["pass"])
        for bad in (
            NEXT,
            LATER.replace("warm", "x"),
            LATER.replace("budget", "reference"),
            LATER.replace(",D,", ",M,"),
        ):
            with self.assertRaises(ValueError):
                holdout(base, memo, parse(bad))
        table = parse(FIRST.replace("budget", "reference").replace("0.1", "10.5"))
        self.assertEqual(fit(table)[0]["minimum"], 2)

    def test_receipt_is_verified_before_reuse(self):
        table = parse(NEXT)
        _, memo = fit(table)
        verify(table, memo)
        broken = copy.deepcopy(memo)
        data = json.loads(broken["proof"])
        data["weights"] = [999, 1]
        broken["proof"] = json.dumps(data)
        with self.assertRaisesRegex(ValueError, "does not verify"):
            verify(table, broken)
        _, blocked = fit(parse(FIRST))
        forged = json.loads(blocked["proof"])
        forged["blocked"][0][1][0][2] = 0
        blocked["proof"] = json.dumps(forged)
        with self.assertRaisesRegex(ValueError, "does not verify"):
            fit(table, blocked)

    def test_real_api_recheck_and_export(self):
        workspace = Workspace(self.db)
        check = workspace.call("/api/partners", {"text": NEXT, "later": LATER})
        self.assertTrue(check["later"]["pass"])
        for text in (FIRST, NEXT):
            response = workspace.call(
                "/api/import",
                {"file": self.filename, "text": text, "revision": workspace.book.revision()},
            )
            self.assertIn("idea", response)
        self.assertEqual(workspace.book.revision(), 5)
        self.assertEqual(workspace.call("/api/state")["ideas"][0]["status"], "passed")
        exported = archive(workspace.book.all())
        snapshot = self.root / "archive.json"
        snapshot.write_text(json.dumps(exported))
        restored = Journal(self.root / "restored.db")
        restored.add(parse_file(snapshot, read(snapshot)), imported=True)
        self.assertEqual(restored.all(), workspace.book.all())
        self.assertEqual(restored.snapshot()["ideas"][0]["status"], "passed")
        prior = restored.all()[1]["panel"]
        self.assertIsInstance(prior["proof"], str)
        self.assertEqual(fit(parse(LOCKED), prior)[0]["searches"], 0)
        self.assertNotIn("a,cold", snapshot.read_text())
        workspace.close()
