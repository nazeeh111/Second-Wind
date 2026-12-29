"""Certificates for all convex combinations of methods on fixed observations.

The search proposes a mixture or a weighted set of necessary tests. A separate
check of the certificate is enough. The user need not trust the optimizer.
See docs/library.md for the construction and scope.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, lcm

from .partners import Group
from .schema import check


def simplify(numbers):
    common = gcd(*numbers)
    check(common > 0 and min(numbers) >= 0, "The weights must define a convex mixture.")
    return tuple(n // common for n in numbers)


def game(rows, pivot_limit=10000):
    """Return two integer strategies for a finite matrix game.

    The columns are methods, the rows are signed lower bounds on their excess
    losses. Subtract from a constant to get positive payoffs B. Maximize sum(x)
    with B-transpose x <= 1 and x nonnegative. The objective's slack prices
    give the other strategy. Bland's pivot order handles ties. Keep an integer
    tableau scaled by the previous pivot to avoid floating point decisions.
    """
    m, n = len(rows), len(rows[0])
    cap = max(map(max, rows)) + 1
    matrix = [
        [cap - row[i] for row in rows] + [int(j == i) for j in range(n)] + [1] for i in range(n)
    ]
    matrix.append([-1] * m + [0] * (n + 1))
    active = list(range(m, m + n))
    denom = 1
    for _ in range(pivot_limit):
        goal = matrix[-1]
        col = next((j for j, r in enumerate(goal[:-1]) if r < 0), None)
        if col is None:
            test = [0] * m
            for idx, line in zip(active, matrix[:-1], strict=True):
                if idx < m:
                    test[idx] = line[-1]
            return simplify(goal[m:-1]), simplify(test)
        candidates = [k for k in range(n) if matrix[k][col] > 0]
        if not candidates:
            raise ArithmeticError("Unbounded positive game.")
        r = min(candidates, key=lambda k: (Fraction(matrix[k][-1], matrix[k][col]), active[k]))
        pivot = matrix[r]
        p = pivot[col]
        for k, line in enumerate(matrix):
            if k != r:
                a = line[col]
                matrix[k] = [(p * y - a * z) // denom for y, z in zip(line, pivot, strict=True)]
        denom = p
        active[r] = col
    return None


def blend(group, weights):
    """Residual vector times the sum of integer weights."""
    active = [(w, col) for w, col in zip(weights, group.errors, strict=True) if w]
    if len(active) == 1 and active[0][0] == 1:
        return active[0][1]
    out = [0] * group.count
    for w, errors in active:
        for i, x in enumerate(errors):
            out[i] += w * x
    return tuple(out)


def margins(groups, weights):
    """Positive is spare mean error allowance. Units match the integer input."""
    mass = sum(weights)
    check(mass > 0 and all(type(w) is int and w >= 0 for w in weights), "Invalid weights.")
    return tuple(
        Fraction(g.limit * mass - sum(map(abs, blend(g, weights))), mass * g.count)
        for g in groups
    )


@dataclass(frozen=True)
class Direction:
    group: int
    mix: tuple[int, ...]
    signs: tuple[int, ...]

    def projection(self, column):
        return sum(s * x for s, x in zip(self.signs, column, strict=True))


@dataclass(frozen=True)
class Challenge:
    """A necessary test. score > 0 excludes any mixture of positive scorers."""

    # Each coefficient vector is bounded by its mass in absolute value.
    coefficients: tuple[tuple[int, ...], ...]
    mass: tuple[int, ...]
    limits: tuple[int, ...]
    names: tuple[str, ...]

    @property
    def constant(self):
        return sum(p * q for p, q in zip(self.limits, self.mass, strict=True))

    @property
    def divisor(self):
        return sum(len(col) * w for col, w in zip(self.coefficients, self.mass, strict=True))

    def scores(self, groups):
        check(
            tuple(g.name for g in groups) == self.names
            and tuple(g.limit for g in groups) == self.limits,
            "Challenge and incoming test conditions differ.",
        )
        out = [-self.constant] * len(groups[0].errors)
        for g, col, mass in zip(groups, self.coefficients, self.mass, strict=True):
            check(
                len(col) == g.count
                and len(g.errors) == len(out)
                and mass >= 0
                and all(abs(x) <= mass for x in col),
                "Invalid challenge coefficients.",
            )
            for i, column in enumerate(g.errors):
                if mass:
                    out[i] += sum(a * b for a, b in zip(col, column, strict=True))
        check(self.divisor > 0, "Empty challenge.")
        return tuple(out)

    def update(self, old_floor, new_score):
        """The minimum entrant share is necessary, never a prediction of success."""
        check(old_floor > 0, "A prior impossibility certificate is required.")
        if new_score > 0:
            return {"excluded": True, "minimum": None}
        return {"excluded": False, "minimum": str(Fraction(old_floor, old_floor - new_score))}


@dataclass(frozen=True)
class Finding:
    status: str
    steps: int
    weights: tuple[int, ...] | None = None
    challenge: Challenge | None = None
    # A compact transcript can regenerate the challenge without saving residuals.
    support: tuple[tuple[int, tuple[int, ...], int], ...] = ()


def challenge_from(groups, support):
    sums = [[0] * g.count for g in groups]
    mass = [0] * len(groups)
    for pos, mix, value in support:
        check(
            type(pos) is int and 0 <= pos < len(groups) and type(value) is int and value > 0,
            "Invalid certificate entry.",
        )
        check(
            len(mix) == len(groups[0].errors)
            and all(type(w) is int and w >= 0 for w in mix)
            and sum(mix) > 0,
            "Invalid certificate mixture.",
        )
        errors = blend(groups[pos], mix)
        mass[pos] += value
        for j, x in enumerate(errors):
            sums[pos][j] += value * ((x > 0) - (x < 0))
    return Challenge(
        tuple(tuple(col) for col in sums),
        tuple(mass),
        tuple(g.limit for g in groups),
        tuple(g.name for g in groups),
    )


def solve_library(groups: tuple[Group, ...], *, max_rounds=128, pivot_limit=10000):
    """Return an exact feasible mixture, a separating test, or undecided.

    The algorithm minimizes a growing lower bound on worst group mean excess.
    It exits as soon as a checkable certificate exists in either direction.
    """
    check(groups and len({g.name for g in groups}) == len(groups), "Use distinct groups.")
    n = len(groups[0].errors)
    check(n > 0 and all(len(g.errors) == n for g in groups), "Inconsistent method counts.")
    common = lcm(*(g.count for g in groups))
    factors = [common // g.count for g in groups]
    tests = []
    rows = []
    known = set()

    def probe(weights):
        failed = False
        for i, g in enumerate(groups):
            errors = blend(g, weights)
            if sum(map(abs, errors)) <= g.limit * sum(weights):
                continue
            failed = True
            signs = tuple((x > 0) - (x < 0) for x in errors)
            if (i, signs) in known:
                continue
            known.add((i, signs))
            test = Direction(i, weights, signs)
            rows.append(tuple((test.projection(col) - g.limit) * factors[i] for col in g.errors))
            tests.append(test)
        return not failed

    # A passing singleton is the simplest witness, followed by the plain average.
    for j in range(n):
        if all(sum(map(abs, g.errors[j])) <= g.limit for g in groups):
            return Finding("feasible", 0, tuple(int(j == i) for i in range(n)))
    if probe((1,) * n):
        return Finding("feasible", 0, (1,) * n)
    for j in range(n):
        probe(tuple(int(i == j) for i in range(n)))

    for step in range(1, max_rounds + 1):
        strategies = game(rows, pivot_limit)
        if strategies is None:
            return Finding("undecided", step)
        weights, distribution = strategies
        # Check the actual separating inequality without using the reported
        # objective value. Strict positivity is essential at a touching point.
        if all(
            sum(x * y for x, y in zip(col, distribution, strict=True)) > 0
            for col in zip(*rows, strict=True)
        ):
            support = tuple(
                (t.group, t.mix, value * factors[t.group])
                for value, t in zip(distribution, tests, strict=True)
                if value
            )
            challenge = challenge_from(groups, support)
            if min(challenge.scores(groups)) <= 0:
                raise ArithmeticError("Could not validate the separation.")
            return Finding("blocked", step, challenge=challenge, support=support)
        before = len(rows)
        if probe(weights):
            return Finding("feasible", step, weights)
        if len(rows) == before:
            raise ArithmeticError("No new signed test for a failed candidate.")
    return Finding("undecided", max_rounds)
