"""What pairs of measurements would change a study?

With a single new column, the old scores in a separating test are constants.
One rejected corner can therefore remove an entire half-plane. Passing
vertices certify the remaining polygon by scaling mixtures by the reciprocal
of the incoming share. See docs/decision-map.md for the quantifiers.
"""

from copy import copy
from fractions import Fraction
from math import lcm

from .early import Problem, Result, decide
from .partial import SCALE
from .regionproof import FORMAT, MAX_CUTS, axes, verify_region
from .schema import check
from .thresholds import coefficient


def encode(p):
    x, y = p
    d = lcm(x.denominator, y.denominator)
    return [str(int(x * d)), str(int(y * d)), str(d)]


def corner_problem(problem, indices, point):
    # Clear denominators across the entire residual problem. Scaling only the
    # selected readings could change which group limits are attainable.
    scale = lcm(*(v.denominator for v in point))
    p = copy(problem)
    p.old = [tuple(v * scale for v in row) for row in problem.old]
    p.bounds = [
        tuple(v * scale for v in row) if row else None for row in problem.bounds
    ]
    for j, v in zip(indices, point, strict=True):
        residual = int((v - p.table.rows[j].observed) * scale)
        p.bounds[j] = (residual, residual)
    p.groups = tuple((name, rows, cap * scale) for name, rows, cap in problem.groups)
    return p, scale


def clip(points, a, b, c):
    """Retain ax + by + c <= 0, including segments and isolated points."""

    def side(p):
        return a * p[0] + b * p[1] + c

    boundary = []
    for i, q in enumerate(points):
        p = points[i - 1]
        u, v = side(p), side(q)
        if u * v < 0:
            boundary.append(
                tuple((u * y - v * x) / (u - v) for x, y in zip(p, q, strict=True))
            )
        if v <= 0:
            boundary.append(q)
    return list(dict.fromkeys(boundary))


def tighten(answer):
    """Choose an extreme separating cut. A strictly positive separator can
    approach an edge forever while never landing on it. Reweight the active
    signs to maximize the entrant score with old scores >= 0 and unit mass.
    The small dual LP has at most one constraint per method.
    """
    constraints = [p for p, _ in answer.proof]
    m = len(constraints)
    n = len(constraints[0].scores)
    if m == 1:
        return answer, ["1"]
    rows = [
        [-p.scores[j] for p in constraints] if j < n - 1 else [1] * m for j in range(n)
    ]
    mat = [
        row + [int(j == k) for k in range(n)] + [int(j == n - 1)]
        for j, row in enumerate(rows)
    ]
    mat.append([-p.scores[-1] for p in constraints] + [0] * (n + 1))
    basis = list(range(m, m + n))
    denom = 1
    for _ in range(2000):
        col = next((j for j, v in enumerate(mat[-1][:-1]) if v < 0), None)
        if col is None:
            mix = [0] * m
            for i, k in enumerate(basis):
                if k < m:
                    mix[k] = mat[i][-1]
            from .library import simplify

            weights = simplify(mix)
            answer = Result(
                "block",
                proof=tuple(
                    (p, w) for p, w in zip(constraints, weights, strict=True) if w
                ),
            )
            scores = answer.totals()
            check(
                min(scores[:-1]) >= 0 and scores[-1] > 0,
                "Missing supporting inequality.",
            )
            return answer, list(map(str, weights))
        valid = [k for k in range(n) if mat[k][col] > 0]
        check(valid, "Unbounded separation problem.")
        k = min(valid, key=lambda i: (Fraction(mat[i][-1], mat[i][col]), basis[i]))
        pivot = mat[k]
        for i, row in enumerate(mat):
            if i != k:
                mat[i] = [
                    (pivot[col] * v - row[col] * p) // denom
                    for v, p in zip(row, pivot, strict=True)
                ]
        denom = pivot[col]
        basis[k] = col
    return None, None


def shape(problem, indices, mode, limit=MAX_CUTS):
    if mode == "worst" and problem.unbounded:
        return {"kind": "unbounded"}
    (lo, hi), (bottom, top) = [
        tuple(map(Fraction, problem.table.rows[i].trial)) for i in indices
    ]
    vertices = [(lo, bottom), (hi, bottom), (hi, top), (lo, top)]
    cuts = []
    fitted = {}
    while True:
        corner = next((v for v in vertices if v not in fitted), None)
        if corner is None:
            return {
                "kind": "shape",
                "cuts": cuts,
                "vertices": [fitted[x] for x in vertices],
            }
        p, scale = corner_problem(problem, indices, corner)
        result = p.solve(mode)
        item = {"at": encode(corner), "proof": result.receipt()}
        if result.kind == "pass":
            fitted[corner] = item
            continue
        if result.kind != "block" or len(cuts) >= limit:
            return {"kind": "limit"}
        result, item["mass"] = tighten(result)
        if result is None:
            return {"kind": "limit"}
        a, b = (coefficient(problem, i, result) for i in indices)
        c = Fraction(result.totals()[-1], scale) - a * corner[0] - b * corner[1]
        vertices = clip(vertices, a, b, c)
        check(corner not in vertices, "Rejected vertex was retained.")
        cuts.append(item)


def region(table, ids, *, initial=None, limit=MAX_CUTS):
    indices = axes(table, ids)
    p = Problem(table)
    if initial is None:
        initial = decide(p).receipt(table)
    check(initial["state"] == "open", "The decision is already settled or incomplete.")
    doc = {
        "format": FORMAT,
        "initial": initial,
        "ids": ids,
        "possible": shape(p, indices, "best", limit),
        "guaranteed": shape(p, indices, "worst", limit),
    }
    if any(doc[key]["kind"] == "limit" for key in ("possible", "guaranteed")):
        return None
    verify_region(table, doc)
    return doc


def points(part):
    return [
        (Fraction(x, d), Fraction(y, d))
        for x, y, d in (map(int, item["at"]) for item in part.get("vertices", ()))
    ]


def area(poly):
    return (
        sum(
            (poly[i - 1][0] * p[1] - p[0] * poly[i - 1][1] for i, p in enumerate(poly)),
            Fraction(0),
        )
        / 2
    )


def report(table, doc):
    ix, iy = axes(table, doc["ids"])
    (l, r), (b, t) = [table.rows[k].trial for k in (ix, iy)]
    rectangle = (r - l) * (t - b)

    def summary(part):
        if part["kind"] != "shape":
            return {"kind": part["kind"]}
        poly = points(part)
        return {
            "kind": ("empty", "point", "line", "polygon")[min(len(poly), 3)],
            "vertices": [[str(x / SCALE), str(y / SCALE)] for x, y in poly],
            "fraction_of_area": str(area(poly) / rectangle),
        }

    return {
        "cases": doc["ids"],
        "not_excluded": summary(doc["possible"]),
        "guarantees": summary(doc["guaranteed"]),
    }
