"""Verify a joint result map from first principles, without a solver or clipping.

All coordinates are in millionths. A triple [p,q,d] denotes (p/d,q/d).
The boundary finder clips a polygon. This checker instead intersects every
pair of supporting lines and verifies the resulting vertex set exactly.
"""

from dataclasses import replace
from fractions import Fraction
from itertools import combinations
from math import gcd
from types import SimpleNamespace

from .schema import check
from .screenproof import certify, grouped, integer, verify

FORMAT = "second-wind/region/1"
MAX_CUTS = 64


def axes(table, ids):
    check(
        isinstance(ids, list)
        and len(ids) == 2
        and all(isinstance(k, str) for k in ids)
        and ids[0] != ids[1],
        "Choose two distinct case IDs.",
    )
    by_id = {r.id: i for i, r in enumerate(table.rows)}
    check(
        all(
            k in by_id and table.rows[by_id[k]].trial and not table.rows[by_id[k]].fixed
            for k in ids
        ),
        "Both cases need a finite, nonzero range.",
    )
    return tuple(by_id[k] for k in ids)


def triple(x, y, d):
    check(d != 0, "Undefined coordinate.")
    h = gcd(x, y, d) * (1 if d > 0 else -1)
    return x // h, y // h, d // h


def unpack(item, bounds, *, exclusion=False):
    fields = {"at", "proof", "mass"} if exclusion else {"at", "proof"}
    check(
        isinstance(item, dict) and set(item) == fields,
        "Incomplete region witness.",
    )
    at = item["at"]
    check(isinstance(at, list) and len(at) == 3, "Use a rational coordinate.")
    x, y, d = map(integer, at)
    (a, b), (c, e) = bounds
    check(
        d > 0 and gcd(x, y, d) == 1 and a * d <= x <= b * d and c * d <= y <= e * d,
        "Invalid map coordinate.",
    )
    return x, y, d


def conditional(table, indices, v):
    # The input panel lives on a decimal grid. Its continuous extension can
    # have rational vertices between grid points. No precision is discarded.
    rows = list(table.rows)
    for k, value in zip(indices, v[:2], strict=True):
        fixed = Fraction(value, v[2])
        rows[k] = replace(rows[k], trial=(fixed, fixed))
    return SimpleNamespace(methods=table.methods, rows=rows, target=table.target)


def intersection_points(planes):
    result = set()
    for (a, b, c), (e, f, g) in combinations(planes, 2):
        det = a * f - b * e
        if det:
            x, y, d = triple(b * g - c * f, c * e - a * g, det)
            if all(i * x + j * y + k * d <= 0 for i, j, k in planes):
                result.add((x, y, d))
    return result


def verify_shape(table, ids, indices, part, mode):
    check(isinstance(part, dict), "Missing region.")
    if mode == "worst" and any(r.trial is None for r in table.rows):
        check(
            part == {"kind": "unbounded"}, "An unbounded case precludes this guarantee."
        )
        return None
    check(
        set(part) == {"kind", "cuts", "vertices"}
        and part["kind"] == "shape"
        and isinstance(part["cuts"], list)
        and len(part["cuts"]) <= MAX_CUTS
        and isinstance(part["vertices"], list)
        and len(part["vertices"]) <= MAX_CUTS + 4,
        "Invalid region size or format.",
    )
    bounds = [table.rows[k].trial for k in indices]
    (left, right), (bottom, top) = bounds
    planes = [(-1, 0, left), (1, 0, -right), (0, -1, bottom), (0, 1, -top)]
    for item in part["cuts"]:
        v = unpack(item, bounds, exclusion=True)
        t = conditional(table, indices, v)
        # A strict witness excludes zero entrant share everywhere, even
        # if another unbounded row was relaxed away. The second vector can
        # then have zeros on the earlier methods and touch a true edge.
        certify(t, item["proof"], mode, "block")
        terms = item["proof"]["tests"]
        raw = item["mass"]
        check(
            isinstance(raw, list) and len(raw) == len(terms), "Invalid support length."
        )
        mass = list(map(integer, raw))
        check(min(mass) >= 0 and sum(mass) > 0, "Support masses must be nonnegative.")
        groups = grouped(t)
        direction = {key: 0 for key in ids}
        old = [0] * (len(table.methods) - 1)
        constant = 0
        for (k, signs, _), m in zip(terms, mass, strict=True):
            for row, letter in zip(groups[k], signs, strict=True):
                debit = m * row.allowance(table.target)
                sign = m * {"+": 1, "-": -1, ".": 0}[letter]
                for j, z in enumerate(row.old):
                    old[j] += sign * (z - row.observed) - debit
                constant -= debit
                if sign and row.id in direction:
                    direction[row.id] += sign
                    constant -= sign * row.observed
                elif sign:
                    pair = [sign * (x - row.observed) for x in row.trial]
                    constant += (min if mode == "best" else max)(pair)
        a, b = direction.values()
        check(
            min(old) >= 0 and a * v[0] + b * v[1] + constant * v[2] > 0,
            "Invalid supporting line.",
        )
        planes.append((a, b, constant))
    expected = intersection_points(planes)
    found = []
    for item in part["vertices"]:
        v = unpack(item, bounds)
        certify(conditional(table, indices, v), item["proof"], mode, "pass")
        found.append(v)
    check(
        len(found) == len(expected) and set(found) == expected,
        "The witnesses do not cover the boundary.",
    )
    # A scrambled order could draw a self-intersecting figure with the same
    # vertex set. Insist on the cyclic counter-clockwise order for a polygon.
    if len(found) > 2:
        for p, q in zip(found, [*found[1:], found[0]], strict=True):
            a = p[1] * q[2] - p[2] * q[1]
            b = p[2] * q[0] - p[0] * q[2]
            c = p[0] * q[1] - p[1] * q[0]
            check(
                all(a * x + b * y + c * d >= 0 for x, y, d in found),
                "Map edges are out of order.",
            )
    return found


def verify_region(table, doc):
    check(
        isinstance(doc, dict)
        and doc.get("format") == FORMAT
        and set(doc) == {"format", "initial", "ids", "possible", "guaranteed"},
        "Unexpected map format.",
    )
    check(
        verify(table, doc["initial"]) == "open", "The initial study must still be open."
    )
    indices = axes(table, doc["ids"])
    for name, mode in (("possible", "best"), ("guaranteed", "worst")):
        verify_shape(table, doc["ids"], indices, doc[name], mode)
    return "open"
