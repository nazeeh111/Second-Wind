"""Independent arithmetic verifier for Second Wind's early decisions.

The verifier imports no optimizer, surrogate, ordering rule or interval search.
Given the input rows and the certificate it checks inequalities, not a trace
of how they were found. Integer values in the proof are decimal strings.
"""

import re
from fractions import Fraction
from math import ceil, floor

from .partial import MAX_VALUE
from .schema import check


def integer(v):
    check(
        isinstance(v, str) and re.fullmatch(r"(?:0|-?[1-9][0-9]{0,2047})", v),
        "Invalid exact integer.",
    )
    return int(v)


def weights(proof, n):
    check(
        set(proof) == {"kind", "weights"}
        and isinstance(proof["weights"], list)
        and len(proof["weights"]) == n,
        "Wrong weight count.",
    )
    w = tuple(map(integer, proof["weights"]))
    check(min(w) >= 0 and sum(w) > 0, "A mixture must have positive total weight.")
    return w


def loss(r, w, mode):
    total = sum(w)
    if mode == "old":
        return abs(sum(x * a for a, x in zip(w, r.old, strict=True)) - r.observed * total)
    if r.trial is None:
        check(mode == "best", "A wild card cannot prove a robust pass with a new member.")
        return 0
    base = sum(a * x for a, x in zip(w[:-1], r.old, strict=True)) - r.observed * total
    low = base + w[-1] * r.trial[0]
    high = base + w[-1] * r.trial[1]
    if mode == "worst":
        return max(abs(low), abs(high))
    return 0 if low <= 0 <= high else min(abs(low), abs(high))


def grouped(table):
    result = {}
    for row in table.rows:
        result.setdefault(row.group, []).append(row)
    return tuple(result.values())


def certify(table, proof, mode, kind, *, axis=None):
    """Validate a weight vector or a separating functional on every column."""
    check(isinstance(proof, dict) and proof.get("kind") == kind, "Unexpected proof type.")
    n = len(table.methods) - int(mode == "old")
    groups = grouped(table)
    if kind == "pass":
        w = weights(proof, n)
        for group in groups:
            allowed = sum(r.allowance(table.target) for r in group)
            check(
                sum(loss(r, w, mode) for r in group) <= sum(w) * allowed,
                "A group fails at these weights.",
            )
        return None
    check(
        kind == "block"
        and set(proof) == {"kind", "tests"}
        and isinstance(proof["tests"], list)
        and 1 <= len(proof["tests"]) <= n,
        "Invalid rejection length.",
    )
    q = [0] * n
    change = 0
    for test in proof["tests"]:
        check(isinstance(test, list) and len(test) == 3, "Invalid signed test.")
        k, signs, value = test
        factor = integer(value)
        check(
            factor > 0 and type(k) is int and 0 <= k < len(groups), "Invalid group or multiplier."
        )
        group = groups[k]
        check(
            isinstance(signs, str) and len(signs) == len(group) and set(signs) <= set("+-."),
            "Use one sign per observation.",
        )
        constant = sum(r.allowance(table.target) for r in group)
        q = [v - constant * factor for v in q]
        for letter, row in zip(signs, group, strict=True):
            if letter == ".":
                continue
            amount = factor if letter == "+" else -factor
            for j, a in enumerate(row.old):
                q[j] += amount * (a - row.observed)
            if mode == "old":
                continue
            check(
                row.trial is not None,
                "Missing values must have zero coefficient in a lower bound.",
            )
            choices = [amount * (v - row.observed) for v in row.trial]
            q[-1] += (max if mode == "worst" else min)(choices)
            if row.id == axis:
                change += amount
    check(min(q) > 0, "The proof does not exclude every method.")
    return tuple(q), change


def verify_band(table, row, data, mode):
    check(isinstance(data, dict), "Missing range proof.")
    kind = data.get("kind")
    if kind == "limit":
        check(set(data) == {"kind"}, "An unfinished search cannot state a range.")
        return
    open_elsewhere = any(r.id != row.id and r.trial is None for r in table.rows)
    if mode == "worst" and open_elsewhere:
        check(data == {"kind": "unbounded"}, "Another unbounded case prevents a robust recipe.")
        return
    start, end = row.trial or (1 - MAX_VALUE, MAX_VALUE - 1)
    lo, hi = start, end
    check(
        kind in ("range", "empty")
        and isinstance(data.get("cuts"), list)
        and len(data["cuts"]) <= 2,
        "Unknown range certificate.",
    )
    for item in data["cuts"]:
        check(
            isinstance(item, dict) and set(item) == {"at", "proof"}, "Invalid endpoint exclusion."
        )
        x = integer(item["at"])
        check(start <= x <= end, "Endpoint outside declared domain.")
        conditional = table.update([(row.id, (x, x))])
        scores, slope = certify(conditional, item["proof"], mode, "block", axis=row.id)
        if slope > 0:
            hi = min(hi, floor(Fraction(x * slope - scores[-1], slope)))
        elif slope < 0:
            lo = max(lo, ceil(Fraction(x * slope - scores[-1], slope)))
        else:
            lo = end + 1
    if kind == "empty":
        check(set(data) == {"kind", "cuts"} and lo > hi, "A value was not ruled out.")
        return
    check(
        set(data) == {"kind", "low", "high", "at_low", "at_high", "cuts"}
        and integer(data["low"]) == lo
        and integer(data["high"]) == hi
        and lo <= hi,
        "The claimed range is not covered by the inequalities.",
    )
    for z, side in ((lo, "at_low"), (hi, "at_high")):
        conditional = table.update([(row.id, (z, z))])
        certify(conditional, data[side], mode, "pass")


def verify(table, receipt):
    check(
        isinstance(receipt, dict)
        and receipt.get("format") == "second-wind/screen/1"
        and receipt.get("input") == table.identity(),
        "This proof belongs to different observations or bounds.",
    )
    state = receipt.get("state")
    check(state in ("already", "reopened", "open", "blocked"), "No proved decision.")
    fields = {"state", "format", "input", "prior", "worst", "best"}
    check(set(receipt) in (fields, fields | {"question"}), "Unexpected certificate fields.")
    certify(table, receipt["prior"], "old", "pass" if state == "already" else "block")
    if state == "already":
        check(
            receipt["best"] is None and receipt["worst"] is None, "Inconsistent earlier answer."
        )
    else:
        certify(table, receipt["best"], "best", "block" if state == "blocked" else "pass")
        if state == "blocked":
            check(receipt["worst"] is None, "A rejection cannot include a robust answer.")
        elif any(r.trial is None for r in table.rows):
            check(
                state == "open" and receipt["worst"] == {"kind": "unbounded"},
                "Missing case has no upper bound.",
            )
        else:
            certify(table, receipt["worst"], "worst", "pass" if state == "reopened" else "block")
    if "question" in receipt:
        q = receipt["question"]
        check(
            state == "open"
            and isinstance(q, dict)
            and set(q) == {"id", "possible", "guaranteed"},
            "Unexpected question.",
        )
        row = next((r for r in table.rows if r.id == q["id"]), None)
        check(row and not row.fixed, "Unknown or already measured case.")
        for label, mode in (("possible", "best"), ("guaranteed", "worst")):
            verify_band(table, row, q[label], mode)
    return state
