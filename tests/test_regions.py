"""Joint decision envelopes, including lower-dimensional and rational faces."""

import copy
import json
import random
import unittest
from fractions import Fraction
from itertools import product
from unittest.mock import patch

from secondwind.__main__ import cli
from secondwind.early import Problem, decide
from secondwind.partial import Panel, Row, read_panel
from secondwind.regionproof import verify_region
from secondwind.regions import area, points, region, report

from .support import scratch
from .test_early import EXAMPLE, expected, random_panels


def contains(poly, x, y):
    if not poly:
        return False
    if not (
        min(i for i, _ in poly) <= x <= max(i for i, _ in poly)
        and min(j for _, j in poly) <= y <= max(j for _, j in poly)
    ):
        return False
    return all(
        (q[0] - p[0]) * (y - p[1]) >= (q[1] - p[1]) * (x - p[0])
        for p, q in zip(poly, [*poly[1:], poly[0]], strict=True)
    )


def state(doc, x, y):
    if contains(points(doc["guaranteed"]), x, y):
        return "reopened"
    return "open" if contains(points(doc["possible"]), x, y) else "blocked"


class JointTests(unittest.TestCase):
    def test_recover_true_edges_without_sampling(self):
        p = read_panel(EXAMPLE)
        d = region(p, ["A7", "B2"])
        self.assertEqual(verify_region(p, d), "open")
        summary = report(p, d)
        self.assertEqual(summary["guarantees"], summary["not_excluded"])
        self.assertEqual(summary["guarantees"]["fraction_of_area"], "8/15")
        self.assertEqual(
            sorted(summary["guarantees"]["vertices"]),
            [["29", "13"], ["39", "11"], ["49", "13"], ["51", "11"]],
        )
        self.assertEqual(state(d, 51000000, 11000000), "reopened")
        self.assertEqual(state(d, 51000000, 11000001), "blocked")
        self.assertIsNone(region(p, ["A7", "B2"], limit=0))

    def test_against_all_linear_inequalities_on_every_grid_point(self):
        checked = 0
        for t in random_panels(85):
            if expected(t) != "open":
                continue
            a, b, *_ = t.rows
            d = region(t, [a.id, b.id])
            self.assertIsNotNone(d)
            for x, y in product(
                range(a.trial[0], a.trial[1] + 1), range(b.trial[0], b.trial[1] + 1)
            ):
                fixed = t.update([(a.id, (x, x)), (b.id, (y, y))])
                self.assertEqual(state(d, x, y), expected(fixed), (t, x, y))
                checked += 1
        self.assertGreater(checked, 1000)

    def test_zero_area_is_not_empty(self):
        def read(extra):
            return read_panel(
                "id,group,observed,budget,Old,New\nA,X,0,0,1,-2..2\nB,Y,0,0,-1,-2..2\n"
                + extra
            )

        line = read("")
        d = region(line, ["A", "B"])
        self.assertEqual(report(line, d)["guarantees"]["kind"], "line")
        self.assertEqual(state(d, -500000, 500000), "reopened")
        self.assertEqual(state(d, -500000, 500001), "blocked")
        point = read("C,Z,0,0,1,-1\n")
        doc = region(point, ["A", "B"])
        self.assertEqual(
            report(point, doc)["guarantees"],
            {"kind": "point", "vertices": [["-1", "1"]], "fraction_of_area": "0"},
        )
        no = read("C,Z,0,0,1,-1..1\n")
        self.assertEqual(
            report(no, region(no, ["A", "B"]))["guarantees"]["kind"], "empty"
        )
        missing = read("C,Z,0,0,1,?\n")
        self.assertEqual(region(missing, ["A", "B"])["guaranteed"]["kind"], "unbounded")

    def test_many_methods_rational_corners_and_axis_symmetry(self):
        rng = random.Random(2427)
        checked = rational = 0
        for _ in range(60):
            rows = tuple(
                Row(
                    "P" + str(j),
                    "G" + str(j % 2),
                    0,
                    rng.randint(0, 2),
                    tuple(rng.randint(-6, 6) for k in range(3)),
                    (-7, 7),
                )
                for j in range(5)
            )
            t = Panel(("A", "B", "C", "New"), "budget", rows)
            if decide(Problem(t)).state != "open":
                continue
            d = region(t, ["P1", "P4"])
            f = region(t, ["P4", "P1"])
            for piece in ("possible", "guaranteed"):
                a = points(d[piece])
                b = points(f[piece])
                self.assertEqual(set(a), {(y, x) for x, y in b})
                self.assertEqual(area(a), area(b))
                rational += sum(x.denominator > 1 or y.denominator > 1 for x, y in a)
            for x, y in product([-7, 0, 7], [-7, 0, 7]):
                reduced = t.update([("P1", (x, x)), ("P4", (y, y))])
                self.assertEqual(state(d, x, y), decide(Problem(reduced)).state)
            checked += 1
        self.assertGreater(checked, 15)
        self.assertGreater(rational, 5)

    def test_reject_scrambled_vertices_missing_edges_or_forged_separators(self):
        t = read_panel(EXAMPLE)
        d = region(t, ["A7", "B2"])
        for attack in (
            "order",
            "cut",
            "vertex",
            "weights",
            "scale",
            "role",
            "mass",
            "omitted",
            "coordinates",
        ):
            f = copy.deepcopy(d)
            p = f["possible"]
            if attack == "order":
                p["vertices"].reverse()
            if attack == "cut":
                p["cuts"].clear()
            if attack == "vertex":
                p["vertices"].pop()
            if attack == "scale":
                p["vertices"][0]["at"][2] = "-1"
            if attack == "weights":
                p["vertices"][0]["proof"]["weights"] = ["1", "0"]
            if attack == "role":
                f["ids"].reverse()
            if attack == "mass":
                p["cuts"][0]["mass"][0] = "-1"
            if attack == "omitted":
                del f["guaranteed"]
            if attack == "coordinates":
                p["cuts"][0]["at"][0] = "0.1"
            with self.assertRaises(ValueError, msg=attack):
                verify_region(t, f)

    def test_cli_joint_request_and_proof_without_optimizer(self):
        root = scratch(self)
        src = root / "sensor.screen.csv"
        src.write_text(EXAMPLE)
        out = root / "decision.proof.json"
        ask = root / "sensor.readings.csv"
        summary = cli(
            [
                "screen",
                str(src),
                "--pair",
                "B2",
                "A7",
                "--proof",
                str(out),
                "--ask",
                str(ask),
            ]
        )
        self.assertEqual(summary["map"]["guarantees"]["fraction_of_area"], "8/15")
        self.assertEqual(
            [s.split(",")[0] for s in ask.read_text().splitlines()], ["id", "B2", "A7"]
        )
        with patch.object(Problem, "solve", side_effect=AssertionError):
            self.assertEqual(
                cli(["screen", str(src), "--verify", str(out)])["map"], ["B2", "A7"]
            )
        broken = json.loads(out.read_text())
        broken["ids"][0] = "A7"
        out.write_text(json.dumps(broken))
        with self.assertRaises(ValueError):
            cli(["screen", str(src), "--verify", str(out)])
        for other in (["--pair", "A7", "A7"], ["--pair", "A7", "B2", "--case", "B2"]):
            with self.assertRaises(ValueError):
                cli(["screen", str(src), *other])
        self.assertEqual(area([]), Fraction(0))
