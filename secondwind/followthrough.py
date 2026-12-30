"""Evaluate a frozen screening recipe on disjoint, complete cases.

The original proof fixes the blend before the new row set is scored.
No search procedure is imported here.
"""

from fractions import Fraction

from .partial import SCALE
from .quality import warnings
from .schema import check
from .screenproof import verify, weights


def score(table, w):
    mass = sum(w)
    groups = []
    for name, ids, budget in table.groups():
        total = 0
        for i in ids:
            row = table.rows[i]
            values = (*row.old, row.trial[0])
            total += abs(
                sum(x * z for x, z in zip(w, values, strict=True)) - mass * row.observed
            )
        groups.append(
            {
                "group": name,
                "cases": len(ids),
                "mean_error": str(Fraction(total, len(ids) * mass * SCALE)),
                "limit": str(Fraction(budget, len(ids) * SCALE)),
                "passed": total <= budget * mass,
            }
        )
    return {"passed": all(g["passed"] for g in groups), "groups": groups}


def assess(original, proof, later):
    state = verify(original, proof)
    check(
        state in ("already", "reopened"), "A follow-up needs a verified fixed recipe."
    )
    check(
        original.methods == later.methods and original.target == later.target,
        "Use the same method columns in order and the same kind of limit.",
    )
    check(
        {r.group for r in original.rows} == {r.group for r in later.rows},
        "Keep every group label from the original study.",
    )
    check(
        {r.id for r in original.rows}.isdisjoint(r.id for r in later.rows),
        "Follow-up cases must have different IDs.",
    )
    check(not later.open, "Include exact readings on every follow-up case.")
    n = len(later.methods)
    frozen = (
        weights(proof["worst"], n)
        if state == "reopened"
        else (*weights(proof["prior"], n - 1), 0)
    )
    checked = score(later, frozen)
    singles = []
    for i, name in enumerate(later.methods):
        single = score(later, tuple(int(i == j) for j in range(n)))
        singles.append({"method": name, **single})
    return {
        "original": original.identity(),
        "later": later.identity(),
        "cases": len(later.rows),
        "recipe": [
            {"method": name, "fraction": str(Fraction(w, sum(frozen)))}
            for name, w in zip(original.methods, frozen, strict=True)
            if w
        ],
        "frozen": checked,
        "individual": singles,
        "equal": score(later, (1,) * n),
        "passing_alone": [s["method"] for s in singles if s["passed"]],
        "warnings": warnings(later),
    }
