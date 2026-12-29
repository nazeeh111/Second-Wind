"""Learn necessary conditions for combining estimates on the same observations.

For any saved sign vector s and residual vector x, dot(s, x) <= sum(abs(x)).
Every correction for these observations has to pass every such test. The sign
vector at a rejected blend is a new test. See docs/partners.md for the proof.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations

from .schema import check


@dataclass(frozen=True)
class Group:
    """All errors are signed integers in the input's common scale."""

    name: str
    limit: int
    errors: tuple[tuple[int, ...], ...]

    def __post_init__(self):
        check(type(self.limit) is int and self.limit >= 0, "Use a nonnegative total error limit.")
        check(self.errors and self.errors[0], "An operating group has no observations.")
        n = len(self.errors[0])
        check(
            all(len(e) == n and all(type(x) is int for x in e) for e in self.errors),
            "All methods must supply one integer residual per observation.",
        )

    @property
    def count(self):
        return len(self.errors[0])

    def mix(self, a, b, w):
        """Return residual numerators with the COMMON denominator of w."""
        u, v = w.numerator, w.denominator - w.numerator
        return tuple(u * x + v * y for x, y in zip(self.errors[a], self.errors[b], strict=True))

    def loss(self, a, b=None, w=Fraction(1)):
        if b is None:
            return Fraction(sum(map(abs, self.errors[a])))
        return Fraction(sum(map(abs, self.mix(a, b, w))), w.denominator)


@dataclass(frozen=True)
class Cut:
    """A remembered test. The origin makes the sign vector reproducible."""

    group: str
    limit: int
    origin: tuple[int, int, Fraction]
    projection: tuple[int, ...]

    def explain(self, a, b, names):
        i, j, w = self.origin
        return {
            "group": self.group,
            "from": [names[i], names[j], str(w)],
            "first": self.projection[a],
            "second": self.projection[b],
            "limit": self.limit,
        }


@dataclass
class Interval:
    lo: Fraction = Fraction(0)
    hi: Fraction = Fraction(1)
    left: Cut | None = None
    right: Cut | None = None
    impossible: Cut | None = None

    @property
    def feasible(self):
        return self.impossible is None and self.lo <= self.hi

    def restrict(self, cut, a, b):
        first, second = cut.projection[a], cut.projection[b]
        if max(first, second) <= cut.limit:
            return
        if min(first, second) > cut.limit:
            self.impossible = cut
            return
        ray = Fraction(cut.limit - second, first - second)
        if first > second and ray < self.hi:
            self.hi, self.right = ray, cut
        if first < second and ray > self.lo:
            self.lo, self.left = ray, cut

    def witnesses(self):
        if self.impossible is not None:
            return [self.impossible]
        return [c for c in (self.left, self.right) if c is not None]


@dataclass
class Verdict:
    a: int
    b: int
    region: Interval = field(default_factory=Interval)
    evaluated: int = 0

    @property
    def feasible(self):
        return self.region.feasible

    @property
    def midpoint(self):
        if not self.feasible:
            raise ValueError("No common weight for these two methods.")
        return (self.region.lo + self.region.hi) / 2

    @property
    def width(self):
        return self.region.hi - self.region.lo if self.feasible else Fraction(-1)

    def report(self, names):
        r = self.region
        return {
            "pair": [names[self.a], names[self.b]],
            "interval": [str(r.lo), str(r.hi)] if self.feasible else None,
            "weight": str(self.midpoint) if self.feasible else None,
            "probes": self.evaluated,
            "proof": [c.explain(self.a, self.b, names) for c in r.witnesses()],
        }


class FailureMemory:
    """A collection of constraints confined to one fixed observation panel.

    Once binary signs have been projected on the available methods, testing
    another pairing against them is independent of the number of observations.
    """

    def __init__(self, names: Sequence[str], groups: Sequence[Group]):
        self.names = tuple(names)
        self.groups = tuple(groups)
        check(
            len(self.names) >= 2 and len(set(self.names)) == len(self.names),
            "Supply at least two different method names.",
        )
        check(
            self.groups and len({g.name for g in self.groups}) == len(self.groups),
            "Use distinct operating groups.",
        )
        check(
            all(len(g.errors) == len(self.names) for g in self.groups),
            "Each group must cover all methods.",
        )
        self.cuts: list[Cut] = []
        self.rejected = {}
        for i in range(len(self.names)):
            misses = []
            for g in self.groups:
                if g.loss(i) > g.limit:
                    self._learn(g, g.errors[i], i, i, Fraction(1))
                    misses.append(g.name)
            if misses:
                self.rejected[i] = misses
        self.initial = len(self.cuts)

    def _learn(self, group, errors, i, j, weight):
        signs = tuple((x > 0) - (x < 0) for x in errors)
        projections = tuple(
            sum(s * x for s, x in zip(signs, column, strict=True)) for column in group.errors
        )
        cut = Cut(group.name, group.limit, (i, j, weight), projections)
        self.cuts.append(cut)
        return cut

    def solve(self, a, b):
        """Find the entire closed subset of [0, 1] or a short contradiction."""
        check(0 <= a < b < len(self.names), "Select a pair in column order.")
        result = Verdict(a, b)
        region = result.region
        for cut in self.cuts:
            region.restrict(cut, a, b)
            if not region.feasible:
                return result

        # Each failing endpoint supplies a new supporting inequality that
        # removes that endpoint. A finite table has finitely many signs.
        passed = set()
        while region.feasible:
            w = region.lo if region.lo not in passed else region.hi
            if w in passed:
                break
            result.evaluated += 1
            valid = True
            for group in self.groups:
                residuals = group.mix(a, b, w)
                if sum(map(abs, residuals)) > group.limit * w.denominator:
                    cut = self._learn(group, residuals, a, b, w)
                    region.restrict(cut, a, b)
                    valid = False
                    if not region.feasible:
                        break
            if valid:
                passed.add(w)
            elif region.feasible and region.lo <= w <= region.hi:
                raise ArithmeticError("A failed boundary did not tighten the interval.")
        return result

    def search(self):
        return [self.solve(a, b) for a, b in combinations(self.rejected, 2)]


def choose(verdicts):
    """Prefer the largest tolerance to error in the blend setting."""
    return max((v for v in verdicts if v.feasible), key=lambda v: v.width, default=None)
