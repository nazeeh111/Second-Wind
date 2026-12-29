import unittest

from secondwind.journal import inspect

from .test_memory import N, T, X, goal, proof, trial, withdraw


def records():
    old = dict(
        goal(N),
        title="Torn fabric",
        observation="Fabric tears near the hem when stretched.",
        cause="Stress collects around each stitch.",
    )
    newer = dict(
        goal(),
        id="tent",
        title="Thin fabric",
        observation="A tent tears at the hem under stress.",
        cause="Each stitch pinches the sheet.",
    )
    source = dict(
        proof("existing", X),
        title="Lattice struts",
        text="Topology optimization spreads load through branching struts.",
    )
    novel = dict(
        proof("fresh"),
        title="Lattice topology",
        field="Architecture",
        text="Load spreads through branching structural struts.",
    )
    return [old, newer, source, novel]


class LearningTest(unittest.TestCase):
    def test_verified_transfer_without_common_words(self):
        events = records()

        def get(seq):
            return next(r for r in inspect(seq) if r["idea"]["id"] == "tent")

        self.assertEqual(get(events)["experience"], [])
        events.append(trial("passed", ["existing"], [X]))
        r = get(events)
        match = next(m for m in r["experience"] if m["id"] == "fresh")
        self.assertEqual(match["terms"], [])
        self.assertEqual(match["receipts"], ["passed"])
        self.assertEqual(match["reason"], "trial")
        self.assertEqual(r["status"], "noted")
        self.assertEqual(get(events + [withdraw("retract", "passed")])["experience"], [])
        self.assertEqual(get(events + [withdraw("remove", "existing")])["experience"], [])
        self.assertEqual(get(events + [withdraw("forget", "memo")])["experience"], [])

    def test_human_bridge_and_correction(self):
        events = records()
        events.append(
            dict(id="r", type="review", date=T, idea="memo", target="existing", useful=True)
        )
        self.assertIn("fresh", [x["id"] for x in inspect(events)[1]["experience"]])
        events.append(
            dict(id="r2", type="review", date=T, idea="memo", target="existing", useful=False)
        )
        self.assertEqual(inspect(events)[1]["experience"], [])
        events.append(withdraw("cancel", "r2"))
        self.assertIn("fresh", [x["id"] for x in inspect(events)[1]["experience"]])

    def test_alternate_success_removes_false_credit(self):
        events = records() + [trial("success", ["existing"], [X])]
        events.extend(
            [
                dict(proof("second", X), title="Unrelated alternative", text="Elastic solution"),
                trial("alternative", ["second"], [X]),
            ]
        )
        self.assertEqual(inspect(events)[1]["experience"], [])

    def test_new_votes_stay_in_separate_lane(self):
        events = records()
        events[1]["observation"] += " Rigid lattice load."
        events[2]["text"] += " Rigid fabric."
        r = inspect(events)[1]
        events.append(
            dict(type="review", id="v", idea="memo", target="existing", date=T, useful=True)
        )
        after = inspect(events)[1]
        self.assertEqual([x["id"] for x in r["leads"]], [x["id"] for x in after["leads"]])
        self.assertTrue(after["leads"])
        self.assertTrue(all(x["learned"] == 0 for x in after["leads"]))
        self.assertEqual(inspect(events)[0]["leads"][0]["id"], "existing")
        self.assertTrue(inspect(events)[0]["leads"][0]["review"])
