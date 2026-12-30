"""Freeze a proof before scoring new cases with the simplest controls."""

import copy
import unittest
from unittest.mock import patch

from secondwind.__main__ import cli
from secondwind.early import Problem
from secondwind.followthrough import assess
from secondwind.partial import read_panel
from secondwind.screen import screen

from .support import scratch
from .test_early import EXAMPLE

LATER = "id,group,observed,budget,Camera,Laser\nB8,Warm,50,1,54,49\nA3,Cold,10,1,7,11\n"


class FollowTests(unittest.TestCase):
    def setUp(self):
        self.first = read_panel(EXAMPLE.replace("25..55", "48"))
        self.proof = screen(self.first)[1]
        self.next = read_panel(LATER)

    def test_miss_seen_with_no_refit(self):
        with patch.object(Problem, "solve", side_effect=AssertionError):
            record = assess(self.first, self.proof, self.next)
        self.assertFalse(record["frozen"]["passed"])
        self.assertFalse(record["equal"]["passed"])
        self.assertEqual(record["frozen"]["groups"][0]["mean_error"], "3/2")
        self.assertEqual(record["passing_alone"], ["Laser"])
        self.assertEqual([r["fraction"] for r in record["recipe"]], ["1/2", "1/2"])

    def test_invalid_rows_or_proof(self):
        for text in (
            LATER.replace("A3", "A7"),
            LATER.replace("Warm", "Hot"),
            LATER.replace("Laser", "New"),
            LATER.replace("11", "11..12"),
            LATER.replace("budget", "reference"),
        ):
            with self.assertRaises(ValueError):
                assess(self.first, self.proof, read_panel(text))
        bad = copy.deepcopy(self.proof)
        bad["worst"]["weights"] = ["1", "0"]
        with self.assertRaises(ValueError):
            assess(self.first, bad, self.next)
        original = read_panel(EXAMPLE)
        with self.assertRaises(ValueError):
            assess(original, screen(original)[1], self.next)

    def test_passing_alone_and_equal(self):
        initial = read_panel(EXAMPLE.replace("54", "50").replace("8,11", "10,11"))
        result = assess(initial, screen(initial)[1], self.next)
        self.assertEqual(result["recipe"], [{"method": "Camera", "fraction": "1"}])
        t = read_panel(LATER.replace("54,49", "54,46").replace("7,11", "7,13"))
        report = assess(self.first, self.proof, t)
        self.assertTrue(report["frozen"]["passed"])
        self.assertTrue(report["equal"]["passed"])
        self.assertEqual(report["passing_alone"], [])

    def test_verification_cli(self):
        root = scratch(self)
        initial = root / "first.csv"
        later = root / "later.csv"
        out = root / "recipe.proof.json"
        initial.write_text(self.first.csv())
        later.write_text(LATER)
        args = ["screen", str(initial), "--later", str(later)]
        receipt = cli([*args, "--proof", str(out)])
        with patch.object(Problem, "solve", side_effect=AssertionError):
            result = cli([*args, "--verify", str(out)])
        self.assertEqual(receipt["later"], result["later"])
        self.assertFalse(result["later"]["frozen"]["passed"])
        self.assertNotIn("B8", out.read_text())
