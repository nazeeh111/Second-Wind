"""Separate impossibility from success on incomplete panels.

Each group is subject to its own absolute-error budget. A single convex
mixture must satisfy all groups. Only the entrant's readings can be missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import lcm

from .library import game
from .partial import Panel
from .schema import check


@dataclass(frozen=True)
class Plane:
    group: int
    signs: str
    scores: tuple[int, ...]


@dataclass(frozen=True)
class Result:
    kind: str
    weights: tuple[int, ...] = ()
    proof: tuple[tuple[Plane, int], ...] = ()
    rounds: int = 0

    def receipt(self):
        if self.kind == "pass":
            return {"kind": "pass", "weights": [str(w) for w in self.weights]}
        if self.kind == "block":
            return {"kind": "block", "tests": [[p.group, p.signs, str(m)] for p, m in self.proof]}
        return {"kind": self.kind}

    def totals(self):
        check(self.kind == "block" and self.proof, "Missing rejection witness.")
        return tuple(
            sum(p.scores[i] * v for p, v in self.proof)
            for i in range(len(self.proof[0][0].scores))
        )


class Problem:
    """Integer residuals on the original scale, with no fabricated readings."""

    def __init__(self, table: Panel):
        self.table = table
        self.n = len(table.methods)
        self.groups = table.groups()
        scale = lcm(*(len(ids) for _, ids, _ in self.groups))
        self.factor = [scale // len(ids) for _, ids, _ in self.groups]
        self.old = [tuple(x - r.observed for x in r.old) for r in table.rows]
        self.bounds = [
            tuple(x - r.observed for x in r.trial) if r.trial else None for r in table.rows
        ]
        self.unbounded = any(b is None for b in self.bounds)
        self.variable = any(not r.fixed for r in table.rows)

    def loss(self, i, weights, mode, offset=None):
        """Return (absolute loss numerator, maximising supporting sign)."""
        if mode != "old" and self.bounds[i] is None:
            check(mode == "best", "No finite upper bound on this row.")
            return 0, "."
        u = offset if offset is not None else sum(x * w for x, w in zip(self.old[i], weights))
        if mode == "old":
            plus, minus = u, -u
        else:
            a, b = self.bounds[i]
            if mode == "worst":
                a, b = b, a
            plus = u + weights[-1] * a
            minus = -u - weights[-1] * b
        if max(plus, minus) <= 0:
            return 0, "."
        return (plus, "+") if plus >= minus else (minus, "-")

    def cut(self, index, signs, mode):
        _, ids, limit = self.groups[index]
        values = [-limit] * (self.n - int(mode == "old"))
        for i, s in zip(ids, signs, strict=True):
            if s == ".":
                continue
            sign = 1 if s == "+" else -1
            for j, x in enumerate(self.old[i]):
                values[j] += sign * x
            if mode != "old":
                b = self.bounds[i]
                values[-1] += sign * b[int((sign < 0) != (mode == "worst"))]
        return Plane(index, signs, tuple(values))

    def solve(self, mode, *, budget=96, pivots=2000, warm=()):
        check(mode in ("old", "best", "worst"), "Use a known feasibility test.")
        if mode == "worst" and self.unbounded:
            return Result("unbounded")
        n = self.n - int(mode == "old")
        tests = []
        matrix = []
        seen = set()

        def probe(w):
            total = sum(w)
            passes = True
            active = [(k, v) for k, v in enumerate(w[: self.n - 1]) if v]
            for j, (_, ids, limit) in enumerate(self.groups):
                loss = 0
                signs = []
                for i in ids:
                    at = sum(self.old[i][k] * v for k, v in active)
                    value, s = self.loss(i, w, mode, at)
                    loss += value
                    signs.append(s)
                if loss > total * limit:
                    passes = False
                    tag = (j, "".join(signs))
                    if tag in seen:
                        continue
                    seen.add(tag)
                    plane = self.cut(j, tag[1], mode)
                    if min(plane.scores) > 0:
                        return Result("block", proof=((plane, 1),))
                    tests.append(plane)
                    matrix.append(tuple(self.factor[j] * x for x in plane.scores))
            return Result("pass", weights=tuple(w)) if passes else None

        # The old methods use all rows. In the optimistic test we can drop a
        # completely unknown row, even for a zero entrant weight. This only
        # relaxes the problem, so a failure of the relaxation is conclusive.
        for w in (
            *warm,
            *(tuple(int(i == j) for i in range(n)) for j in reversed(range(n))),
            (1,) * n,
        ):
            check(len(w) == n and min(w) >= 0 and sum(w) > 0, "Invalid proposal.")
            result = probe(w)
            if result:
                return result
        for step in range(1, budget + 1):
            proposals = game(matrix, pivots)
            if proposals is None:
                break
            w, dual = proposals
            support = tuple(
                (plane, amount * self.factor[plane.group])
                for plane, amount in zip(tests, dual, strict=True)
                if amount
            )
            reject = Result("block", proof=support, rounds=step)
            if min(reject.totals()) > 0:
                return reject
            previous = len(matrix)
            result = probe(w)
            if result:
                return Result(result.kind, result.weights, result.proof, step)
            if len(matrix) <= previous:
                raise ArithmeticError("The proposed mixture did not refine the constraints.")
        return Result("limit", rounds=budget)

    def lower_gap(self, result):
        denom = sum(len(self.groups[test.group][1]) * amount for test, amount in result.proof)
        return Fraction(min(result.totals()), denom)


@dataclass(frozen=True)
class Decision:
    state: str
    prior: Result
    best: Result | None = None
    worst: Result | None = None

    def receipt(self, table):
        return {
            "format": "second-wind/screen/1",
            "input": table.identity(),
            "state": self.state,
            "prior": self.prior.receipt(),
            "best": self.best.receipt() if self.best else None,
            "worst": self.worst.receipt() if self.worst else None,
        }


def decide(problem, *, prior=None, budget=96):
    # Within an adaptive run, only the candidate cells change. The caller may
    # retain the old proof for exactly that run. Exported answers are rechecked.
    old = prior or problem.solve("old", budget=budget)
    if old.kind == "pass":
        return Decision("already", old)
    if old.kind != "block":
        return Decision("limit", old)
    best = problem.solve("best", budget=budget)
    if best.kind == "block":
        return Decision("blocked", old, best)
    if best.kind != "pass":
        return Decision("limit", old, best)
    worst = (
        problem.solve("worst", budget=budget, warm=(best.weights,)) if problem.variable else best
    )
    state = {"pass": "reopened", "limit": "limit"}.get(worst.kind, "open")
    return Decision(state, old, best, worst)
