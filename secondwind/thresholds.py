"""Calculate what the next reading can prove before it is available.

On a single unknown column a separating inequality has only one changing
score. Its sign cuts off a whole half-line. Two endpoint recipes cover the
interval between them by perspective interpolation.
"""

from __future__ import annotations

from fractions import Fraction
from math import ceil, floor

from .early import Problem
from .partial import MAX_VALUE, plain
from .schema import check


def axis(row):
    return row.trial if row.trial is not None else (1 - MAX_VALUE, MAX_VALUE - 1)


def endpoint(table, i, value, mode, *, budget=96):
    updated = table.update([(table.rows[i].id, (value, value))])
    task = Problem(updated)
    return task.solve(mode, budget=budget)


def coefficient(problem, case, proof):
    group_index, where = next(
        (j, ids.index(case)) for j, (_, ids, _) in enumerate(problem.groups) if case in ids
    )
    return sum(
        amount * {"+": 1, "-": -1, ".": 0}[cut.signs[where]]
        for cut, amount in proof.proof
        if cut.group == group_index
    )


def band(problem, index, mode, *, limit=196):
    """Prove both ends by inequalities and exact endpoint witnesses.

    Exclusion at a midpoint discards at least half a search interval. A
    successful probe proves a whole subinterval directly from its slack.
    """
    table = problem.table
    if mode == "worst" and any(r.trial is None for j, r in enumerate(table.rows) if j != index):
        return {"kind": "unbounded"}
    lo, hi = axis(table.rows[index])
    left, right = None, None
    exclusions = {}
    attempts = 0
    _, ids, allowed = next(g for g in problem.groups if index in g[1])
    for _ in range(limit):
        if lo > hi:
            return {"kind": "empty", "cuts": list(exclusions.values())}
        if left and left[0] == lo and right[0] == hi:
            return {
                "kind": "range",
                "low": str(lo),
                "high": str(hi),
                "at_low": left[1],
                "at_high": right[1],
                "cuts": list(exclusions.values()),
            }
        if attempts == 0:
            x = lo
        elif attempts == 1:
            x = hi
        elif not left:
            x = (lo + hi) // 2
        elif left[0] > lo:
            x = (lo + left[0] - 1) // 2
        else:
            x = (hi + right[0] + 1) // 2
        attempts += 1
        result = endpoint(table, index, x, mode)
        if result.kind == "pass":
            w = result.weights
            a, b = lo, hi
            if w[-1]:
                spare = allowed * sum(w) - sum(
                    problem.loss(i, w, mode)[0] for i in ids if i != index
                )
                center = table.rows[index].observed * w[-1] - sum(
                    v * u for v, u in zip(problem.old[index], w[:-1], strict=True)
                )
                a = max(a, ceil(Fraction(center - spare, w[-1])))
                b = min(b, floor(Fraction(center + spare, w[-1])))
            check(a <= x <= b, "The witness does not support its own value.")
            if not left or a < left[0]:
                left = (a, result.receipt())
            if not right or b > right[0]:
                right = (b, result.receipt())
            continue
        if result.kind != "block":
            return {"kind": "limit"}
        amount = result.totals()[-1]
        slope = coefficient(problem, index, result)
        cut = {"at": str(x), "proof": result.receipt()}
        if not slope:
            return {"kind": "empty", "cuts": [cut]}
        root = Fraction(x) - Fraction(amount, slope)
        if slope < 0:
            lo = max(lo, ceil(root))
            exclusions["low"] = cut
        else:
            hi = min(hi, floor(root))
            exclusions["high"] = cut
        if lo <= x <= hi or (left and (lo > left[0] or hi < right[0])):
            raise ArithmeticError("Inconsistent endpoint exclusion.")
    return {"kind": "limit"}


def threshold(problem, index, *, limit=196):
    check(index in problem.table.open, "Choose an unobserved case or a range.")
    possible = band(problem, index, "best", limit=limit)
    guaranteed = band(problem, index, "worst", limit=limit)
    if possible["kind"] == "range" and guaranteed["kind"] == "range":
        check(
            int(possible["low"])
            <= int(guaranteed["low"])
            <= int(guaranteed["high"])
            <= int(possible["high"]),
            "Inconsistent ranges.",
        )
    return {"id": problem.table.rows[index].id, "possible": possible, "guaranteed": guaranteed}


def readable(item):
    if item["kind"] != "range":
        return {"kind": item["kind"]}
    lo, hi = int(item["low"]), int(item["high"])
    return {
        "kind": "range",
        "from": plain(lo) if lo > 1 - MAX_VALUE else None,
        "through": plain(hi) if hi < MAX_VALUE - 1 else None,
    }


def recipe(item, x):
    """Interpolate a certified closed band. x is an integer in millionths."""
    check(item.get("kind") == "range", "No certified interval.")
    lo, hi = int(item["low"]), int(item["high"])
    check(lo <= x <= hi, "Outside the certified interval.")
    left, right = ([int(s) for s in item[k]["weights"]] for k in ("at_low", "at_high"))
    if not left[-1] or x == lo:
        return tuple(left)
    if not right[-1] or x == hi:
        return tuple(right)
    return tuple(
        (hi - x) * right[-1] * a + (x - lo) * left[-1] * b
        for a, b in zip(left, right, strict=True)
    )
