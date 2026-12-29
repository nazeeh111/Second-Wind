import unittest

from secondwind.api import Workspace
from secondwind.journal import Journal

from .support import scratch
from .test_memory import N, T, X, goal, proof, trial, withdraw


class ChangesTest(unittest.TestCase):
    def test_change_digest_and_expiry(self):
        w = Workspace(scratch(self) / "archive.sqlite")
        b = w.book
        b.add(goal(N))
        b.add(proof("clock", X, until="2025-05-20"))
        b.add(trial("trial", ["clock"], [X]))
        earlier = w.call("/api/since?revision=1&through=3&as_of=2025-05-01")
        self.assertEqual(earlier[0]["before"], "waiting")
        self.assertEqual(earlier[0]["after"], "passed")
        self.assertEqual(earlier[0]["support"], ["clock"])
        self.assertEqual(earlier[0]["trials"], ["trial"])
        change = b.since(3, earlier="2025-05-20", as_of="2025-05-21")
        self.assertEqual(change[0]["lost"], ["clock"])
        self.assertEqual(change[0]["inactive_trials"], ["trial"])
        self.assertEqual(b.since(3, as_of=T), [])
        for rev in [-1, 4, False]:
            with self.assertRaises(ValueError):
                b.since(rev)
        self.assertEqual(b.revision(), 3)
        w.close()

    def test_late_arrival_and_undo(self):
        b = Journal(scratch(self) / "copy.sqlite3")
        b.add(goal(N))
        b.add(dict(proof("old", X), date="2020-01-01"))
        self.assertEqual(b.since(1, as_of=T)[0]["after"], "testable")
        self.assertFalse(b.between(T, "2025-01-02"))
        b.add(withdraw("reverse", "old"))
        self.assertEqual(b.since(2)[0]["after"], "waiting")
        b.add(withdraw("restore", "reverse"))
        self.assertEqual(b.since(2), [])

    def test_new_measurement_disclosed_if_status_did_not_move(self):
        b = Journal(scratch(self) / "n.sqlite3")
        b.add([goal(N), proof("clock", X)])
        uncertain = dict(X, value=[900, 1100])
        b.add(trial("uncertain", ["clock"], [uncertain], "uncertain"))
        row = b.since(2)[0]
        self.assertEqual(row["before"], row["after"])
        self.assertEqual(row["trials"], ["uncertain"])
