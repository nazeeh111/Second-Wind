import unittest
from pathlib import Path

from secondwind.contrasts import compare_cases, from_table
from secondwind.journal import Journal
from secondwind.planner import active_at

from .support import scratch
from .test_memory import withdraw

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/shunyi.trials.csv"


def series(name="trial", values=(161, 144, 125, 92), **kw):
    return [
        dict(row, id=name + "-" + row["arm"], case=name, value=value, **kw)
        for row, value in zip(from_table(EXAMPLE.read_text()), values)
    ]


class ContrastTest(unittest.TestCase):
    def test_shunyi_marginal_and_combined(self):
        records = from_table(EXAMPLE.read_text())
        result = compare_cases(records)[0]
        self.assertEqual(result["status"], "joint_only")
        self.assertEqual(result["additive"], 108)
        self.assertEqual(result["extra"], 16)
        self.assertEqual(compare_cases(records[:-1])[0]["status"], "pair_open")

    def test_distinguish_threshold_from_superadditivity(self):
        result = compare_cases(series(values=(10, 15, 17, 18), op=">=", target=18))[0]
        self.assertEqual(result["status"], "joint_only")
        self.assertEqual(result["extra"], -4)
        simpler = compare_cases(series(values=(10, 18, 17, 25), op=">=", target=18))[0]
        self.assertEqual(simpler["status"], "single_fits")
        self.assertEqual(simpler["extra"], 0)

    def test_no_cross_protocol_leakage(self):
        a = series("one")
        b = series("two", values=(161, 144, 125))
        c = series("three", protocol="another protocol")
        partial = next(r for r in compare_cases(b + c) if r["case"] == "two")
        self.assertIsNone(partial["advice"])
        record = next(r for r in compare_cases(a + b + c) if r["case"] == "two")
        self.assertEqual(record["advice"]["wins"], 1)
        self.assertEqual(record["advice"]["count"], 1)
        records = active_at(a + b + c + [withdraw("undo", "one-both", "2026-12-28")], "2026-12-28")
        self.assertTrue(all(r.get("advice") is None for r in compare_cases(records)))

    def test_disagreement_blocks(self):
        a = series()
        b = dict(a[1], id="conflict", value=100)
        self.assertEqual(compare_cases(a + [b])[0]["status"], "cell_conflict")
        self.assertEqual(
            compare_cases(a + [dict(b, value=a[1]["value"])])[0]["status"], "joint_only"
        )

    def test_minimal_withdrawal_notice(self):
        root = scratch(self)
        b = Journal(root / "book.sqlite")
        rows = series()
        b.add(rows[:3])
        self.assertEqual(b.snapshot()["combinations"][0]["status"], "pair_open")
        receipt = b.add(rows[-1])
        self.assertEqual(receipt["changes"][0]["after"], "joint_only")
        self.assertEqual(b.preview(rows[-1]["id"])["changes"][0]["after"], "pair_open")
        self.assertEqual(b.snapshot(through=3)["combinations"][0]["status"], "pair_open")
        self.assertEqual(b.snapshot()["combinations"][0]["status"], "joint_only")
