"""An interpretation stays linked to the material it was read from."""

import unittest
from pathlib import Path

from secondwind.feeds import parse_file
from secondwind.journal import Journal, inspect
from secondwind.schema import validate

from .support import scratch

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def read(f):
    path = EXAMPLES / f
    return parse_file(path, path.read_text())[0]


def prepare():
    project = read("readout.wind.md")
    paper = read("readout.ris")
    result = dict(
        type="evidence",
        id="sample",
        date="2019-08-10",
        title="Channel sample rate",
        field="Instrumentation",
        source=paper["source"],
        from_lead=paper["id"],
        grade="reported",
        text="Verified on the VERITAS readout in the 2019 paper.",
        offers=[dict(metric="sample_rate", value=250, unit="MS/s", where=dict(facility="VERITAS"))],
    )
    return project, paper, result


class ParentTest(unittest.TestCase):
    def test_live_provenance(self):
        book = Journal(scratch(self) / "sample.sqlite")
        project, paper, result = prepare()
        book.add([project, paper])
        first = book.snapshot()["ideas"][0]
        self.assertEqual(first["status"], "waiting")
        self.assertEqual(first["mentions"][0]["mentions"][0]["span"], "250 MS/s")
        book.add(result)
        self.assertEqual(book.snapshot()["ideas"][0]["status"], "testable")
        self.assertEqual(book.preview(paper["id"])["ideas"][0]["status"], "waiting")
        end = dict(
            id="end",
            type="trial",
            idea=project["id"],
            date="2020-01-01",
            text="Purpose of test only.",
            using=[result["id"]],
            observed=result["offers"],
            verdict="pass",
            source="Illustration",
        )
        book.add(end)
        for kind in ("challenge", "withdraw"):
            event = dict(
                id=kind, type=kind, target=paper["id"], date="2021-01-01", text="Review source"
            )
            if kind == "challenge":
                event["source"] = "Audit"
            book.add(event)
            snapshot = book.snapshot()
            self.assertFalse(snapshot["history"][2]["active"])
            self.assertEqual(snapshot["ideas"][0]["status"], "waiting")
            self.assertIn("end", snapshot["ideas"][0]["orphan_trials"])
            book.add(
                dict(
                    id="undo-" + kind,
                    type="withdraw",
                    date="2021-01-01",
                    text="Validated",
                    target=kind,
                )
            )
            self.assertEqual(book.snapshot()["ideas"][0]["status"], "passed")
        self.assertEqual(book.snapshot(through=2)["ideas"][0]["status"], "waiting")

    def test_facts_do_not_outlive_sources_or_ignore_context(self):
        project, paper, result = prepare()
        limited = dict(paper, until="2023-12-01")
        self.assertEqual(inspect([project, limited, result], "2024-01-01")[0]["status"], "waiting")
        wrong = dict(result, offers=[dict(result["offers"][0], where={"facility": "MAGIC"})])
        self.assertEqual(inspect([project, paper, wrong])[0]["status"], "waiting")
        with self.assertRaises(ValueError):
            validate(dict(result, grade="measured"))
        db = Journal(scratch(self) / "sample.sqlite")
        for change in (
            dict(from_lead="missing"),
            dict(from_lead=project["id"]),
            dict(date="2011-10-01"),
        ):
            with self.assertRaises(ValueError):
                db.add([project, paper, dict(result, **change)])
            self.assertEqual(db.revision(), 0)
        db.add([project, paper, result])
        with self.assertRaises(ValueError):
            db.add(dict(result, id="derived", from_lead="sample"))
