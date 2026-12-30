"""Check the screen against all supporting half-spaces on small finite panels."""

import copy
import itertools
import random
import unittest
from fractions import Fraction

from secondwind.early import Problem, decide
from secondwind.partial import Panel, Row, interval, read_panel, reply
from secondwind.purchases import lower_bounds, priority
from secondwind.screenproof import certify, verify
from secondwind.thresholds import recipe, threshold

EXAMPLE = """id,group,observed,budget,cost,Camera,Laser
A7,Warm,50,1,1,54,25..55
B2,Cold,10,1,3,8,11..13
"""


def two_feasible(table, worst):
    # Enumerate the complete finite family of linear inequalities on the
    # entrant's share. No use of the minimax solver or its cutting planes.
    first, last = Fraction(0), Fraction(1)
    for group in {r.group for r in table.rows}:
        rows = [r for r in table.rows if r.group == group]
        cap = sum(r.allowance(table.target) for r in rows)
        for choices in itertools.product((-1, 0, 1), repeat=len(rows)):
            before = after = 0
            for s, r in zip(choices, rows, strict=True):
                before += s * (r.old[0] - r.observed)
                ends = [s * (v - r.observed) for v in r.trial]
                after += (max if worst else min)(ends)
            if before > cap and after > cap:
                return False
            if before <= cap and after <= cap:
                continue
            bound = Fraction(cap - before, after - before)
            if after > before:
                last = min(last, bound)
            else:
                first = max(first, bound)
    return first <= last


def expected(table):
    if all(
        sum(
            abs(r.old[0] - r.observed) - r.allowance(table.target)
            for r in table.rows
            if r.group == g
        )
        <= 0
        for g in {r.group for r in table.rows}
    ):
        return "already"
    if not two_feasible(table, False):
        return "blocked"
    return "reopened" if two_feasible(table, True) else "open"


def random_panels(count):
    rng = random.Random(519226)
    for _ in range(count):
        rows = []
        for j in range(3):
            low = rng.randint(-8, 4)
            high = low + rng.randint(1, 9)
            rows.append(
                Row(
                    f"case{j}",
                    str(j // 2),
                    rng.randint(-2, 2),
                    rng.randrange(5),
                    (rng.randint(-6, 7),),
                    (low, high),
                    rng.randrange(1, 12),
                )
            )
        yield Panel(("Old", "New"), "budget", tuple(rows))


class EarlyTests(unittest.TestCase):
    def test_measurement_boundaries(self):
        t = read_panel(EXAMPLE)
        for x, s in (
            (25, "blocked"),
            (28, "blocked"),
            (29, "open"),
            (38, "open"),
            (39, "reopened"),
            (48, "reopened"),
            (49, "reopened"),
            (50, "open"),
            (51, "open"),
            (52, "blocked"),
        ):
            value = x * 1000000
            measured = t.update([("A7", (value, value))])
            decision = decide(Problem(measured))
            self.assertEqual(verify(measured, decision.receipt(measured)), s)
        p = Problem(t)
        result = decide(p)
        question = threshold(p, 0)
        self.assertEqual(
            (question["possible"]["low"], question["possible"]["high"]), ("29000000", "51000000")
        )
        self.assertEqual(
            (question["guaranteed"]["low"], question["guaranteed"]["high"]),
            ("39000000", "49000000"),
        )
        self.assertEqual(priority(p, result)[1], [0])
        self.assertEqual(verify(t, {**result.receipt(t), "question": question}), "open")

    def test_every_small_endpoint(self):
        opened = 0
        for t in random_panels(80):
            p = Problem(t)
            decision = decide(p)
            self.assertEqual(verify(t, decision.receipt(t)), expected(t))
            if decision.state != "open":
                continue
            opened += 1
            for i, row in enumerate(t.rows):
                ask = threshold(p, i)
                verify(t, {**decision.receipt(t), "question": ask})
                for x in range(row.trial[0], row.trial[1] + 1):
                    active = t.update([(row.id, (x, x))])
                    for name, mode in (("possible", "best"), ("guaranteed", "worst")):
                        band = ask[name]
                        inside = band["kind"] == "range" and int(band["low"]) <= x <= int(
                            band["high"]
                        )
                        self.assertEqual(inside, two_feasible(active, mode == "worst"))
                        if inside:
                            proposed = {
                                "kind": "pass",
                                "weights": list(map(str, recipe(band, x))),
                            }
                            certify(active, proposed, mode, "pass")
        self.assertGreater(opened, 10)

    def test_cost_bound_for_every_possible_small_purchase(self):
        for t in random_panels(35):
            p = Problem(t)
            initial = decide(p)
            if initial.state != "open":
                continue
            bounds = lower_bounds(p, initial)
            for actions in itertools.product(
                *[(None, *range(r.trial[0], r.trial[1] + 1)) for r in t.rows]
            ):
                edits = [
                    (r.id, (x, x)) for x, r in zip(actions, t.rows, strict=True) if x is not None
                ]
                if not edits:
                    continue
                key = {"reopened": "pass", "blocked": "block"}.get(expected(t.update(edits)))
                if key:
                    self.assertGreaterEqual(len(edits), bounds[key]["count"])
                    price = sum(
                        r.cost for x, r in zip(actions, t.rows, strict=True) if x is not None
                    )
                    self.assertGreaterEqual(price, bounds[key]["cost"])

    def test_missing_and_exact(self):
        t = read_panel("case\tactual\treference\tOne\tTwo\n1\t0\t1\t3\t?\n2\t1\t1\t4\t")
        self.assertEqual(t, read_panel(t.csv()))
        self.assertEqual(decide(Problem(t)).state, "open")
        self.assertEqual(threshold(Problem(t), 0)["guaranteed"]["kind"], "unbounded")
        failed = reply(t, "id,Two\n1,5\n")
        self.assertEqual(decide(Problem(failed)).state, "blocked")
        success = reply(t, "id,Two\n1,0\n2,1\n")
        self.assertEqual(decide(Problem(success)).state, "reopened")
        self.assertEqual(read_panel("id,observed,budget,A,B\nX,4,0,4,?").open, (0,))
        already = read_panel("id,observed,budget,A,B\nX,4,0,4,?")
        self.assertEqual(verify(already, decide(Problem(already)).receipt(already)), "already")

    def test_no_circular_confirmation(self):
        # A recipe that changes with a future answer is not a universal recipe.
        t = read_panel("id,observed,budget,A,B\nrow,0,0,2,-3..-1")
        q = threshold(Problem(t), 0)
        self.assertEqual(decide(Problem(t)).state, "open")
        self.assertEqual(q["guaranteed"]["kind"], "range")
        self.assertEqual(q["guaranteed"]["low"], "-3000000")
        self.assertEqual(q["guaranteed"]["high"], "-1000000")
        self.assertNotEqual(q["guaranteed"]["at_low"], q["guaranteed"]["at_high"])

    def test_bad_table_or_update_refused(self):
        for source in (
            EXAMPLE.replace("B2", "A7"),
            EXAMPLE.replace("50,1,1", "50,-1,1"),
            EXAMPLE.replace("25..55", "40..2"),
            EXAMPLE.replace("25..55", "NaN"),
            EXAMPLE.replace("Camera", "laser"),
            EXAMPLE.replace(",54,", ",?,"),
            EXAMPLE.replace("A7", "=A7"),
            EXAMPLE.replace("50,1,1", "50,1,0"),
        ):
            with self.assertRaises(ValueError):
                read_panel(source)
        t = read_panel(EXAMPLE)
        for data in (
            "id,Laser\nA7,56",
            "id,Laser\nZ,47",
            "id,Camera\nA7,43",
            "id,Laser\nA7,47\nA7,48",
            "id,Laser\nA7,?",
        ):
            with self.assertRaises(ValueError):
                reply(t, data)
        self.assertEqual(reply(t, "id,Laser\nA7,39..41").rows[0].trial, interval("39..41"))

    def test_proof_tamper_and_replay(self):
        t = read_panel(EXAMPLE)
        p = Problem(t)
        d = decide(p)
        sheet = {**d.receipt(t), "question": threshold(p, 0)}
        for edit in (
            "bad_weight",
            "edited_interval",
            "wrong_sign",
            "other_state",
            "prior",
            "omitted_cut",
            "negative_multiplier",
        ):
            r = copy.deepcopy(sheet)
            if edit == "bad_weight":
                r["question"]["guaranteed"]["at_high"]["weights"] = ["1", "0"]
            elif edit == "edited_interval":
                r["question"]["possible"]["low"] = "1"
            elif edit == "wrong_sign":
                r["prior"]["tests"][0][1] = "."
            elif edit == "other_state":
                r["state"] = "reopened"
            elif edit == "prior":
                r["input"] = "changed"
            elif edit == "omitted_cut":
                r["question"]["possible"]["cuts"].pop()
            else:
                r["worst"]["tests"][0][2] = "-1"
            with self.assertRaises(ValueError, msg=edit):
                verify(t, r)
        changed = reply(t, "id,Laser\nB2,12")
        with self.assertRaises(ValueError):
            verify(changed, sheet)

    def test_budget_limit_never_gives_a_verdict(self):
        t = read_panel(EXAMPLE)
        band = threshold(Problem(t), 0, limit=1)
        self.assertEqual(band["possible"], {"kind": "limit"})
        with self.assertRaises(ValueError):
            verify(t, {"state": "limit"})
