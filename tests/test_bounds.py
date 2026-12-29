"""Conservative geometry across every allowed corner of a timing box."""

from itertools import product
from unittest import TestCase

from secondwind.bounds import separate
from secondwind.sky import analyse


class TimingEnvelope(TestCase):
    def setUp(self):
        self.curve = dict(target="A", band="X", points=[[2450000 + i / 8, 10.0] for i in range(18)])
        self.one = dict(target="A", epoch=2450001, period=0.5, duration=0.125)
        self.errors = dict(epoch=0.015625, period=0.015625, duration=0.03125)

    def test_cover_grid(self):
        result = separate(self.curve, self.one, self.one, self.errors)
        included = []
        for direction in product((-1, 0, 1), repeat=3):
            other = dict(self.one)
            for (key, e), sign in zip(self.errors.items(), direction, strict=True):
                other[key] += sign * e
            indices = set(analyse(self.curve, other)["indices"])
            included.append(indices)
            self.assertTrue(set(result["must_include"]) <= indices <= set(result["could_include"]))
        self.assertFalse(result["disjoint"])
        self.assertTrue(set.union(*included) <= set(result["could_include"]))
        self.assertTrue(set(result["must_include"]) <= set.intersection(*included))

    def test_earlier_and_later_cycles(self):
        other = dict(self.one, epoch=2450001.25)
        clear = separate(self.curve, self.one, other, self.errors, 0)
        self.assertTrue(clear["disjoint"])
        self.assertEqual(clear["conservative_minimum_gap_hours"], 3)
        touch = separate(self.curve, self.one, other, self.errors, 0, 180)
        self.assertEqual(touch["conservative_minimum_gap_hours"], 0)
        self.assertFalse(touch["disjoint"])
        with self.assertRaises(ValueError):
            separate(self.curve, self.one, dict(other, target="B"), self.errors)
        with self.assertRaises(ValueError):
            separate(self.curve, self.one, other, self.errors, 6)
        with self.assertRaises(ValueError):
            separate(self.curve, self.one, other, self.errors, 1, -1)

    def test_empty_span_is_not_evidence(self):
        clock = dict(self.one, epoch=2450004, period=8)
        answer = separate(self.curve, self.one, clock, self.errors, 0)
        self.assertFalse(answer["disjoint"])
        self.assertIsNone(answer["conservative_minimum_gap_hours"])
        self.assertEqual(answer["checked_windows"], 0)
