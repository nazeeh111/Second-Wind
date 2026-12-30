"""Brute force every purchase and outcome on small panels with unequal prices."""

import copy
import json
import unittest
from itertools import combinations, product
from unittest.mock import patch

from secondwind.__main__ import cli
from secondwind.design import design
from secondwind.designproof import verify_design
from secondwind.early import Problem
from secondwind.partial import read_panel

from .support import scratch
from .test_early import EXAMPLE, expected, random_panels


def exhaustive(t):
    found = {"reopened": None, "blocked": None}
    for k in (1, 2):
        for selected in combinations(t.open, k):
            rows = [t.rows[j] for j in selected]
            price = sum(r.cost for r in rows)
            for values in product(*(range(r.trial[0], r.trial[1] + 1) for r in rows)):
                fixed = t.update(
                    [(r.id, (x, x)) for r, x in zip(rows, values, strict=True)]
                )
                status = expected(fixed)
                if status in found:
                    found[status] = min(price, found[status] or price)
    return found


PAIR = "id,group,observed,budget,cost,First,Incoming\na,Separate,0,0,4,1,-2..2\nb,Other,0,0,3,-1,-2..2\n"


class DesignTests(unittest.TestCase):
    def test_all_purchases_and_all_readings(self):
        n = 0
        for t in random_panels(100):
            if expected(t) != "open":
                continue
            targets = exhaustive(t)
            summary, doc = design(t)
            with patch.object(Problem, "solve", side_effect=AssertionError):
                replay = verify_design(t, doc)
            for key, goal in (("reopen", "reopened"), ("rule_out", "blocked")):
                r = summary[key]
                self.assertEqual(replay[key], r)
                observed = targets[goal]
                if r["status"] == "excluded":
                    self.assertIsNone(observed)
                elif r["status"] == "minimum":
                    self.assertEqual(observed, r["cost"], (t, r))
                elif r["status"] == "candidate":
                    self.assertLessEqual(r["lower_bound"], observed)
                    self.assertLessEqual(observed, r["cost"])
                elif observed is not None:
                    self.assertLessEqual(r["lower_bound"], observed)
            n += 1
        self.assertGreater(n, 40)

    def test_pair_needed_and_reject_forgery(self):
        t = read_panel(PAIR)
        r, doc = design(t)
        self.assertEqual(r["reopen"]["status"], "minimum")
        self.assertEqual(r["reopen"]["cost"], 7)
        self.assertEqual(r["rule_out"]["cost"], 3)
        self.assertEqual(r["options"], 3)
        self.assertEqual(set(r["reopen"]["cases"]), {"a", "b"})
        for kind in ("name", "cost", "duplicate", "plaintext", "cut", "weight", "sign"):
            changed = copy.deepcopy(doc)
            table = t
            if kind == "name":
                changed["rule_out"]["readings"][0][0] = "invented"
            if kind == "cost":
                table = read_panel(PAIR.replace(",4,1,", ",1,1,"))
            if kind == "duplicate":
                changed["reopen"]["readings"] *= 2
            if kind == "plaintext":
                changed["reopen"]["readings"][0][1] = "1..2"
            if kind == "cut":
                changed["cuts"][0]["tests"][0][2] = "-4"
            if kind == "weight":
                changed["blends"][0]["weights"] = ["1", "0"]
            if kind == "sign":
                changed["rule_out"]["proof"]["tests"][0][1] = "."
            with self.assertRaises(ValueError, msg=kind):
                verify_design(table, changed)
        # Stripping a supporting proof cannot preserve a minimum claim by fiat.
        omitted = {**doc, "cuts": []}
        self.assertEqual(verify_design(t, omitted)["reopen"]["status"], "candidate")

    def test_unknown_and_limits(self):
        for text in (EXAMPLE.replace("25..55", "?"), EXAMPLE.replace("25..55", "48")):
            with self.assertRaises(ValueError):
                design(read_panel(text))
        limited, _ = design(read_panel(EXAMPLE), limit=0)
        for k in ("reopen", "rule_out"):
            self.assertEqual(limited[k]["status"], "incomplete")
        t = "id,observed,budget,A,B\n" + "\n".join(
            f"id{i},0,1,4,-3..5" for i in range(65)
        )
        with self.assertRaises(ValueError):
            design(read_panel(t))

    def test_cli_goal_and_proof(self):
        root = scratch(self)
        src = root / "input.screen.csv"
        src.write_text(PAIR)
        proof = root / "out.proof.json"
        ask = root / "input.readings.csv"
        start = ["screen", str(src), "--design"]
        with self.assertRaises(ValueError):
            cli([*start, "--ask", str(ask)])
        with self.assertRaises(ValueError):
            cli([*start, "--case", "a"])
        self.assertFalse(ask.exists())
        record = cli(
            [*start, "--goal", "reopen", "--ask", str(ask), "--proof", str(proof)]
        )
        self.assertEqual(record["design"]["reopen"]["cost"], 7)
        self.assertEqual(len(ask.read_text().splitlines()), 3)
        self.assertNotIn("Earlier", ask.read_text())
        self.assertEqual(
            [s.split(",")[1] for s in ask.read_text().splitlines()[1:]], ["", ""]
        )
        self.assertNotIn("cost", json.loads(proof.read_text())["reopen"])
        with patch.object(Problem, "solve", side_effect=AssertionError):
            checked = cli(["screen", str(src), "--verify", str(proof)])
        self.assertEqual(checked["design"]["reopen"]["status"], "minimum")
        self.assertEqual(checked["design"]["rule_out"]["cost"], 3)
