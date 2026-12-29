import itertools
import random
import sqlite3
import unittest

from lab.cases import fact, idea, need, paper
from secondwind.api import Workspace
from secondwind.journal import Conflict, Journal
from secondwind.language import suggestion
from secondwind.planner import Index, Search
from secondwind.schema import compare, loads

from .support import scratch

T = "2025-01-01"
N = need("latency", "<=", 1, "ms", path="full")
X = fact("latency", 1000, "us", path="full")
Y = fact("latency", 1100, "us", path="full")


def goal(*needs, **kw):
    return idea(
        "memo",
        T,
        "design",
        "Stop the delay",
        "Sensors",
        "Data arrived late.",
        "The converter is slow.",
        "It was the clock.",
        "Measure it again.",
        needs=list(needs),
        **kw,
    )


def proof(k, *offers, **kw):
    return paper(
        k, T, k, "Timing", "Measured time transfer across a fiber link.", "Log " + k, *offers, **kw
    )


def withdraw(k, target, day=T):
    return dict(type="withdraw", date=day, id=k, target=target, text="Corrected source.")


def trial(k, using, observed, verdict="pass", **kw):
    return dict(
        type="trial",
        date=T,
        id=k,
        idea="memo",
        using=using,
        observed=observed,
        verdict=verdict,
        text="Paired trial",
        source="Run 1",
        **kw,
    )


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.root = scratch(self)
        self.book = Journal(self.root / "db.sqlite3")

    def put(self, *items):
        return self.book.add(list(items))

    def result(self, **kw):
        return self.book.snapshot(**kw)["ideas"][0]

    def test_real_trajectory(self):
        w = Workspace(self.root / "mine.sqlite3")
        b = w.demo

        def status(when):
            return b.snapshot(as_of=when)["ideas"][0]["status"]

        self.assertEqual(
            [
                status(t)
                for t in ["2005-07-01", "2007-10-03", "2019-04-12", "2019-08-08", "2020-07-20"]
            ],
            ["waiting", "partial", "partial", "testable", "passed"],
        )
        self.assertEqual(b.preview("veritas-readout")["ideas"][0]["status"], "partial")
        self.assertEqual(status("2020-07-20"), "passed")
        self.assertEqual(w.book.revision(), 0)
        snap = b.snapshot(as_of="2026-12-28")
        solar = next(r for r in snap["ideas"] if r["idea"]["id"] == "solar")
        self.assertEqual(solar["status"], "partial")
        self.assertEqual(solar["questions"][0]["measure"][0]["system"], "roof491")
        self.assertEqual(solar["questions"][0]["measure"][0]["need"]["metric"], "power_retention")
        self.assertEqual(solar["questions"][0]["existing"], ["pv26"])
        self.assertIn("context", [m["reason"] for m in solar["issues"] if m["id"] == "pv25"])

    def test_decimal_and_interval(self):
        self.assertEqual(compare(N, X), "meets")
        self.assertEqual(compare(N, Y), "miss")
        self.assertEqual(compare(N, dict(X, value=[950, 1001])), "uncertain")
        self.assertEqual(compare(N, dict(X, unit="m")), "unit")
        self.assertEqual(compare(N, dict(X, where={})), "context")
        self.assertEqual(compare(need("x", "=", 0.3, "s"), fact("x", 300, "ms")), "meets")
        self.assertEqual(
            compare(need("x", ">=", 97, "%"), fact("x", [0.97, 0.98], "fraction")), "meets"
        )
        self.assertEqual(compare(need("x", "<=", 1, "KiB"), fact("x", 1025, "B")), "miss")

    def test_contradictory_reports_only_same_conditions(self):
        self.put(goal(N), proof("fast", X, system="one"), proof("slow", Y, system="one"))
        self.assertEqual(self.result()["status"], "disputed")
        self.put(withdraw("retracted", "slow"))
        self.assertEqual(self.result()["status"], "testable")
        self.put(proof("slow2", Y, system="two"))
        self.assertEqual(self.result()["status"], "testable")
        self.put(proof("slow3", dict(Y, where={"path": "other"}), system="one"))
        self.assertEqual(self.result()["status"], "testable")

    def test_trial_cannot_mix_routes(self):
        a = need("efficiency", ">=", 80, "%")
        self.put(goal(alternatives=[[N], [a]]), proof("clock", X))
        for bad in (
            trial("fake", ["clock"], [fact("efficiency", 90, "%")], route=1),
            trial("fake", ["clock"], [fact("efficiency", 90, "%")], route=0),
            trial("fake", ["clock"], [X]),
        ):
            with self.assertRaises(ValueError):
                self.put(bad)
        self.put(trial("ok", ["clock"], [X], route=0))
        self.assertEqual(self.result()["status"], "passed")

    def test_joint_contradiction_and_undo(self):
        self.put(goal(N), proof("clock", X), trial("ok", ["clock"], [X]))
        self.put(trial("bad", ["clock"], [Y], "fail"))
        self.assertEqual(self.result()["status"], "disputed")
        self.put(withdraw("undo", "bad"))
        self.assertEqual(self.result()["status"], "passed")
        self.put(withdraw("redo", "undo"))
        self.assertEqual(self.result()["status"], "disputed")
        self.put(
            dict(
                type="challenge", id="issue", date=T, target="clock", text="Timing", source="Review"
            )
        )
        self.assertEqual(self.result()["status"], "waiting")
        self.assertEqual(set(self.result()["orphan_trials"]), {"ok", "bad"})
        self.assertEqual(self.result(through=3)["status"], "passed")

    def test_reversible_ordinary_view(self):
        self.put(
            goal(N),
            proof("clock", X),
            withdraw("correction", "clock"),
            withdraw("reversal", "correction"),
        )
        self.assertEqual(self.result()["status"], "testable")
        self.assertEqual(
            [r["active"] for r in self.book.snapshot()["history"]], [True, True, False, True]
        )
        self.assertEqual(self.book.preview("reversal")["ideas"][0]["status"], "waiting")
        with self.assertRaises(ValueError):
            self.book.preview("absent")

    def test_same_device_and_exclusions(self):
        angle = need("angle", ">=", 3, "deg", "test")
        self.put(
            goal(dict(N, same="test"), angle),
            proof("one", X, system="a"),
            proof("two", fact("angle", 3, "deg"), system="b"),
        )
        self.assertEqual(self.result()["status"], "partial")
        self.put(proof("three", fact("angle", 4, "deg"), system="a", excludes=["one"]))
        self.assertEqual(self.result()["status"], "partial")
        self.put(proof("four", X, system="b"))
        self.assertEqual(self.result()["essential"], ["four", "two"])
        self.assertEqual(self.result()["status"], "testable")

    def test_cycles_and_missing_upstream(self):
        a, b, c = (need(k, "=", 1, "ok") for k in ("sync", "transport", "clock"))
        offers = lambda n: {k: v for k, v in n.items() if k != "op"}
        self.put(
            goal(a),
            proof("network", offers(a), requires=[b]),
            proof("loop", offers(b), requires=[a]),
            proof("fiber", offers(b), requires=[c]),
        )
        before = self.result()
        self.assertEqual(before["status"], "waiting")
        self.assertTrue(any(row["reason"] == "cycle" for row in before["issues"]))
        suggestion = next(q for q in before["questions"] if q["measure"][0]["need"] == c)
        self.assertEqual(suggestion["existing"], ["fiber", "network"])
        self.assertEqual(self.book.revision(), 4)
        self.put(proof("clock", offers(c)))
        self.assertEqual(self.result()["essential"], ["clock", "fiber", "network"])
        self.put(withdraw("drop", "clock"))
        self.assertEqual(self.result()["status"], "waiting")

    def test_salvage_and_untrusted_abstract(self):
        self.put(goal(N))
        a = proof("article")
        with self.assertRaises(ValueError):
            self.put(dict(a, offers=[X]))
        self.put(a)
        self.assertEqual(self.result()["status"], "waiting")
        self.put(dict(goal(N), id="old", source="log", salvage=[X]))
        r = self.book.snapshot()["ideas"]
        self.assertEqual(r[0]["essential"], ["old"])
        self.assertEqual(r[1]["essential"], [])
        self.assertEqual(r[1]["status"], "waiting")

    def test_optional_and_necessary_references(self):
        self.put(goal(N), proof("a", X), proof("b", X))
        r = self.result()
        self.assertEqual(r["plan_count"], 2)
        self.assertEqual(r["essential"], [])
        self.assertEqual(self.book.preview("a")["ideas"][0]["essential"], ["b"])
        self.put(trial("t", ["a"], [Y], "fail"))
        self.assertEqual(self.result()["status"], "testable")
        self.assertEqual(self.result()["essential"], ["b"])

    def test_incremental_notices_and_expiry(self):
        self.put(goal(N))
        batch = self.put(dict(proof("late", X), date="2025-02-03", until="2025-02-28"))
        self.assertEqual(batch["changes"], [])
        self.assertEqual(self.result(as_of="2025-02-03", through=1)["status"], "waiting")
        self.assertEqual(self.result(as_of="2025-02-28")["status"], "testable")
        self.assertEqual(self.result(as_of="2025-03-01")["status"], "waiting")
        self.assertEqual(self.book.between("2025-02-01", "2025-02-20")[0]["after"], "testable")
        self.assertEqual(self.book.between("2025-02-28", "2025-03-01")[0]["lost"], ["late"])

    def test_durable_atomic_idempotent(self):
        item = goal(N)
        self.put(item)
        self.assertEqual(self.book.add(item, expected=0)["added"], [])
        with self.assertRaises(Conflict):
            self.book.add(proof("a", X), expected=0)
        with self.assertRaises(Conflict):
            self.put(proof("a", X), dict(item, title="Edited"))
        with self.assertRaises(ValueError):
            self.put(proof("a", X), withdraw("bad", "unrecorded"))
        reopened = Journal(self.book.path)
        self.assertEqual(reopened.revision(), 1)
        self.assertEqual(reopened.all(), [item])

    def test_preserve_unknown_database(self):
        file = self.root / "unknown"
        db = sqlite3.connect(file)
        db.execute("create table sample(id int)")
        db.commit()
        db.close()
        before = file.read_bytes()
        with self.assertRaises(ValueError):
            Journal(file)
        self.assertEqual(file.read_bytes(), before)

    def test_fail_closed(self):
        for x in (
            dict(X, value=True),
            dict(X, value=[2, 1]),
            dict(X, value=float("nan")),
            dict(X, value=float("inf")),
            dict(X, value="1000"),
            dict(X, unit=""),
        ):
            with self.assertRaises(ValueError):
                self.put(proof("bad", x))
        with self.assertRaises(ValueError):
            loads('{"id":"a","id":"b"}')
        with self.assertRaises(ValueError):
            loads('{"value":NaN}')
        self.assertIsNone(suggestion("Sintering stalls at high pressure"))
        limited = Search(Index([goal(N), proof("clock", X)]), goal(N), limit=1).run()
        self.assertTrue(limited["bounded"])
        self.assertEqual(limited["status"], "incomplete")

    def test_feedback_does_not_rewrite_evidence(self):
        self.put(
            dict(
                goal(N),
                observation="Time transfer is required across a fiber link because clocks drift apart and timestamps disagree.",
            ),
            proof("one", X),
            proof("two", X),
        )
        r = self.result()
        self.assertEqual({a["id"] for a in r["leads"]}, {"one", "two"})
        self.put(dict(id="good", type="review", idea="memo", target="one", useful=True, date=T))
        self.assertGreater(
            next(l["learned"] for l in self.result()["leads"] if l["id"] == "two"), 0
        )
        self.put(dict(id="review", type="review", idea="memo", target="one", useful=False, date=T))
        a = self.result()
        self.assertEqual(r["plans"], a["plans"])
        self.assertNotIn("one", [x["id"] for x in a["leads"]])
        self.assertTrue(all(link["learned"] < 0 for link in a["leads"]))
        self.put(withdraw("undo", "review"))
        self.assertTrue(self.result()["leads"][0]["review"])
        self.put(withdraw("removegood", "good"))
        self.assertEqual(self.result(), r)

    def test_random_small_search_agrees_with_enumeration(self):
        rng = random.Random(719)
        for _ in range(120):
            constraints = [need("m" + str(i), ">=", 1, "unit") for i in range(3)]
            memo = goal(*constraints)
            members = []
            for i in range(6):
                indices = rng.sample(range(3), rng.randint(1, 3))
                excludes = ["p" + str(j) for j in range(i) if rng.random() < 0.2]
                members.append(
                    proof(
                        "p" + str(i),
                        *[fact("m" + str(j), rng.choice([0, 1, 2]), "unit") for j in indices],
                        excludes=excludes,
                    )
                )
            solutions = []
            for count in range(1, 7):
                for batch in itertools.combinations(members, count):
                    ids = {e["id"] for e in batch}
                    if any(set(e["excludes"]) & ids for e in batch):
                        continue
                    if any(prev <= ids for prev in solutions):
                        continue
                    covered = {o["metric"] for e in batch for o in e["offers"] if o["value"] >= 1}
                    if len(covered) == 3:
                        solutions.append(ids)
            result = Search(Index([memo] + members), memo).run()
            self.assertFalse(result["bounded"])
            self.assertEqual(
                {frozenset(p["ids"]) for p in result["plans"]}, set(map(frozenset, solutions))
            )


if __name__ == "__main__":
    unittest.main()
