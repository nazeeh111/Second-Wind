from copy import deepcopy
from unittest import TestCase

from lab.cases import fact, need
from secondwind.agenda import exercise
from secondwind.api import Workspace

from .support import scratch
from .test_memory import N, T, goal, proof


class AgendaTest(TestCase):
    def test_sample_service_and_no_writes(self):
        work = Workspace(scratch(self) / "private.sqlite3")
        empty = work.call("/api/agenda")
        self.assertEqual(empty["eligible"], 0)
        count = work.demo.revision()
        plan = work.call("/api/agenda?space=examples")
        best = plan["options"][0]
        self.assertEqual(best["count"], 3)
        self.assertEqual(best["only_together"], ["station"])
        self.assertEqual({x["id"] for x in best["projects"]}, {"mount", "station", "solar"})
        self.assertEqual({plan["readings"][k]["system"] for k in best["readings"]}, {"roof491"})
        self.assertEqual(work.demo.revision(), count)
        self.assertEqual(work.book.revision(), 0)
        self.assertEqual(work.call("/api/agenda?space=examples&through=1")["eligible"], 1)
        work.close()

    def test_unit_equivalence_limits_and_actual_evidence(self):
        a = goal(N)
        b = dict(goal(need("latency", "<=", 1000, "us", path="full")), id="second")
        c = dict(goal(need("latency", "<=", 2, "ms", path="full")), id="third")
        events = [a, b, c]
        before = deepcopy(events)
        r = exercise(events)
        self.assertEqual(events, before)
        self.assertEqual(r["candidates"], 2)
        self.assertEqual(r["options"][0]["count"], 3)
        self.assertEqual(len(r["options"][0]["readings"]), 1)
        ev = proof("report", fact("latency", 1, "ms", path="full"))
        self.assertFalse(exercise(events + [ev])["options"])
        self.assertEqual(exercise(events + [dict(ev, date="2026-01-01")], T), r)

    def test_incompatible_systems_and_missing_prerequisites(self):
        cond = need("mass", "<=", 24, "kg", "device")
        a = goal(cond, need("area", ">=", 1.9, "m²", "device", site="a"))
        b = dict(goal(cond, need("area", ">=", 1.9, "m²", "device", site="b")), id="next")
        events = [
            a,
            b,
            proof("left", fact("area", 2, "m²", site="a"), system="one"),
            proof("right", fact("area", 2, "m²", site="b"), system="two"),
        ]
        cases = exercise(events)
        self.assertTrue(all(z["count"] <= 1 for z in cases["options"] if len(z["readings"]) == 1))
        self.assertFalse(any(z["only_together"] for z in cases["options"]))
        p = proof("regulator", fact("power", 3, "W"), requires=[N])
        r = exercise([goal(need("power", ">=", 2, "W")), p, dict(goal(N), id="sibling")])
        self.assertEqual(r["options"][0]["count"], 2)
        self.assertIn("regulator", r["options"][0]["projects"][0]["existing"])

    def test_joint_is_a_measured_counterfactual_of_the_plan(self):
        a = goal(N, need("power", "<=", 5, "W"))
        result = exercise([a])
        self.assertEqual(len(result["options"]), 1)
        self.assertEqual(result["options"][0]["only_together"], ["memo"])
        actual = [a, proof("fast", fact("latency", 1, "ms", path="full"))]
        self.assertEqual(len(exercise(actual)["options"][0]["readings"]), 1)
        self.assertEqual(exercise(actual)["options"][0]["only_together"], [])
