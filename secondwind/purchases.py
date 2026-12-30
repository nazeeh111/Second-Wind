"""Plan test purchases without allowing a prediction into a certificate.

Use the same prior, favorable and adverse witnesses as the solver. A
midpoint or a learned estimate can prioritize a query. None can close it.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from math import ceil
from statistics import median_low

from .early import Problem
from .schema import check


def floor_cost(items, need):
    """Count and fractional-knapsack cost bounds for a necessary gain."""
    remaining = need
    rank = sorted(((a, c) for a, c in items if a > 0), reverse=True)
    count = 0
    for value, _ in rank:
        remaining -= value
        count += 1
        if remaining <= 0:
            break
    if remaining > 0:
        return None
    cost = Fraction(0)
    remaining = need
    for gain, price in sorted(rank, key=lambda r: Fraction(r[0], r[1]), reverse=True):
        cost += Fraction(min(remaining, gain) * price, gain)
        remaining -= gain
        if remaining <= 0:
            break
    cheapest = sum(sorted(c for _, c in rank)[:count])
    return {"count": count, "cost": max(cheapest, ceil(cost))}


def lower_bounds(problem, d):
    """Necessary purchases before a robust pass or a conclusive rejection.

    Each added measurement is an exact reading of one row. The lower bounds
    concern the original groups, costs and intervals, with no further change.
    """
    if d.state != "open":
        return None
    table = problem.table
    unknown = [r for r in table.rows if r.trial is None]
    if unknown:
        return {
            "pass": {"count": len(unknown), "cost": sum(r.cost for r in unknown)},
            "block": None,
        }
    # Every old column scores strictly above zero under the adverse witness.
    # The entrant must remove at least its entire excess from this witness.
    credit = [[0, 0] for _ in table.rows]
    for plane, mass in d.worst.proof:
        ids = problem.groups[plane.group][1]
        for i, c in zip(ids, plane.signs, strict=True):
            if c != ".":
                credit[i][int(c == "+")] += mass
    improvements = [
        (max(credit[i]) * (r.trial[1] - r.trial[0]), r.cost) for i, r in enumerate(table.rows)
    ]
    must_pass = floor_cost(improvements, d.worst.totals()[-1])
    # To reject a fixed favorable mixture, some group must exceed its spare
    # allowance. One tick suffices for the strict inequality on integer sums.
    w = d.best.weights
    checks = []
    for _, ids, cap in problem.groups:
        room = cap * sum(w)
        losses = []
        for i in ids:
            least = problem.loss(i, w, "best")[0]
            most = problem.loss(i, w, "worst")[0]
            room -= least
            losses.append((most - least, table.rows[i].cost))
        check(room >= 0, "Invalid favorable witness.")
        result = floor_cost(losses, room + 1)
        if result:
            checks.append(result)
    check(must_pass and checks, "Invalid opposing witnesses.")
    return {
        "pass": must_pass,
        "block": {key: min(x[key] for x in checks) for key in ("count", "cost")},
    }


def surrogate(problem):
    """Mix earlier methods by their agreement with already measured arrivals."""
    n = problem.n - 1
    fixed = [(i, r.trial[0] - r.observed) for i, r in enumerate(problem.table.rows) if r.fixed]
    # Inverse error with shrinkage to the median. Keep all arithmetic rational.
    errors = [sum(abs(problem.old[i][j] - new) for i, new in fixed) for j in range(n)]
    regularizer = 1 + median_low(errors)
    w = [Fraction(1, regularizer + error) for error in errors]
    mass = sum(w)
    guesses = []
    for i, r in enumerate(problem.table.rows):
        if r.trial is None:
            guess = round(sum(a * x for a, x in zip(w, r.old, strict=True)) / mass)
        else:
            guess = sum(r.trial) // 2
        guesses.append(guess)
    return guesses


def priority(problem, d, batch=1):
    """Aim observations at a single missing proof. Tie-break by input order."""
    check(d.state == "open", "The run has no outstanding question.")
    table = problem.table
    pending = table.open
    check(type(batch) is int and 1 <= batch <= 256, "Choose a batch of 1 to 256.")
    guesses = surrogate(problem)
    proxy = Problem(
        replace(
            table,
            rows=tuple(
                replace(r, trial=(x, x)) for r, x in zip(table.rows, guesses, strict=True)
            ),
        )
    )
    projected = proxy.solve("best")
    # Rank difficult rows even when the projection yields no separation.
    fallback = {}
    for _, ids, limit in problem.groups:
        for i in ids:
            e = problem.old[i]
            fallback[i] = Fraction((1 + sum(map(abs, e))) * len(ids), max(1, limit))
    progress = {}
    if projected.kind == "block":
        gains = {i: [0] * problem.n for i in pending}
        for plane, mass in projected.proof:
            ids = problem.groups[plane.group][1]
            for i, s in zip(ids, plane.signs, strict=True):
                if s == "." or i not in gains:
                    continue
                factor = mass if s == "+" else -mass
                bounds = table.rows[i].trial
                if bounds is None:
                    for k, a in enumerate(problem.old[i]):
                        gains[i][k] += factor * a
                    gains[i][-1] += factor * (guesses[i] - table.rows[i].observed)
                else:
                    gains[i][-1] += factor * (guesses[i] - bounds[int(s == "-")])
        current = list(projected.totals())
        for row in gains.values():
            for k, delta in enumerate(row):
                current[k] -= delta
        for i, row in gains.items():
            influence = sum(
                min(value, 1 - now) if now <= 0 else min(0, now + value - 1)
                for value, now in zip(row, current, strict=True)
            )
            progress[i] = influence
        strategy = "challenge"
    elif projected.kind == "pass" and not problem.unbounded:
        weights = projected.weights
        for _, ids, cap in problem.groups:
            excess = sum(problem.loss(i, weights, "worst")[0] for i in ids) - cap * sum(weights)
            for i in ids:
                gain = problem.loss(i, weights, "worst")[0] - proxy.loss(i, weights, "best")[0]
                progress[i] = max(0, min(excess, gain))
        strategy = "confirm"
    else:
        strategy = "disagreement"

    def score(i):
        cost = table.rows[i].cost
        return Fraction(progress.get(i, 0), cost), fallback[i] / cost, -i

    return strategy, sorted(pending, key=score, reverse=True)[:batch]


def readings(problem, d):
    """Report group results without losing the exact pass and fail decision."""
    if d.state not in ("already", "reopened"):
        return []
    mode = "old" if d.state == "already" else "worst"
    w = (d.prior if mode == "old" else d.worst).weights
    out = []
    for name, ids, budget in problem.groups:
        used = sum(problem.loss(i, w, mode)[0] for i in ids)
        out.append(
            {
                "group": name,
                "size": len(ids),
                "allowance": str(budget),
                "loss": str(Fraction(used, sum(w))),
                "spare": str(Fraction(budget * sum(w) - used, len(ids) * sum(w))),
            }
        )
    return out
