"""Check what can be learned from one or two bounded readings.

No optimizers. A bank of signed inequalities excludes progress toward a pass.
A second bank of blends covers corners where rejection is impossible. Only
the checker infers a minimum price, by examining every cheaper subset.
"""

from itertools import combinations, product

from .partial import interval, plain
from .schema import check
from .screenproof import certify, grouped, loss, verify, weights

FORMAT = "second-wind/design/1"
MAX_OPEN = 64
MAX_ROWS = 2048
MAX_BANK = 512


def eligible(table):
    check(
        len(table.rows) <= MAX_ROWS and len(table.open) <= MAX_OPEN,
        f"Search up to {MAX_OPEN} uncertain readings and {MAX_ROWS} total rows.",
    )
    check(
        all(r.trial for r in table.rows),
        "Give every missing reading a finite range before pricing outcomes.",
    )


def subsets(table, order=None):
    order = table.open if order is None else tuple(order)
    choices = [s for n in (1, 2) for s in combinations(order, n)]
    return sorted(choices, key=lambda s: (sum(table.rows[i].cost for i in s), len(s)))


def cut_bank_entry(table, proof):
    # With a positive score for every earlier column, a pass requires the
    # last score to fall to zero or below. The most a fixed new value can
    # reduce that score is attained at one of its two endpoints.
    columns, _ = certify(table, proof, "worst", "block")
    indexes = {r.id: i for i, r in enumerate(table.rows)}
    masses = [[0, 0] for _ in table.rows]
    groups = grouped(table)
    for key, signs, value in proof["tests"]:
        factor = int(value)
        for ch, row in zip(signs, groups[key], strict=True):
            if ch != ".":
                masses[indexes[row.id]][ch == "+"] += factor
    gains = [
        max(cols) * (row.trial[1] - row.trial[0])
        for cols, row in zip(masses, table.rows, strict=True)
    ]
    return columns[-1], gains


def pass_excluded(cuts, request):
    return any(sum(gain[i] for i in request) < need for need, gain in cuts)


def blend_bank_entry(table, proof):
    # A blend that passes at a particular corner also passes the optimistic
    # problem. Its group slack can witness many other corners at no solve cost.
    certify(table, proof, "best", "pass")
    w = weights(proof, len(table.methods))
    mass = sum(w)
    spare = {}
    cost = []
    for row in table.rows:
        base = loss(row, w, "best")
        spare[row.group] = (
            spare.get(row.group, 0) + mass * row.allowance(table.target) - base
        )
        offset = (
            sum(a * b for a, b in zip(row.old, w[:-1], strict=True))
            - mass * row.observed
        )
        cost.append(
            (row.group, tuple(abs(offset + w[-1] * x) - base for x in row.trial))
        )
    return spare, cost


def covered(blends, selection):
    for spare, cost in blends:
        debit = {}
        for i, side in selection:
            name, pair = cost[i]
            debit[name] = debit.get(name, 0) + pair[side]
        if all(amount <= spare[name] for name, amount in debit.items()):
            return True
    return False


def corners(request):
    return [
        tuple(zip(request, bits, strict=True))
        for bits in product((0, 1), repeat=len(request))
    ]


def checked_example(table, example, state):
    check(
        isinstance(example, dict)
        and set(example) == {"readings", "proof"}
        and isinstance(example["readings"], list)
        and 1 <= len(example["readings"]) <= 2,
        "A design needs one or two hypothetical readings.",
    )
    answers = []
    by = {table.rows[i].id: table.rows[i] for i in table.open}
    for row in example["readings"]:
        check(
            isinstance(row, list)
            and len(row) == 2
            and all(isinstance(x, str) for x in row)
            and row[0] in by,
            "The design needs unresolved cases.",
        )
        value = interval(row[1])
        check(
            value and value[0] == value[1] and plain(value[0]) == row[1],
            "Use an exact hypothetical reading.",
        )
        answers.append((row[0], value))
    after = table.update(answers)
    if state == "reopen":
        certify(after, example["proof"], "worst", "pass")
    else:
        certify(after, example["proof"], "best", "block")
    return {
        "cost": sum(by[name].cost for name, _ in answers),
        "cases": [name for name, _ in answers],
        "example": dict(example["readings"]),
    }


def verify_design(table, doc):
    eligible(table)
    check(
        isinstance(doc, dict)
        and doc.get("format") == FORMAT
        and set(doc) == {"format", "initial", "cuts", "blends", "reopen", "rule_out"},
        "Wrong experiment design format.",
    )
    check(verify(table, doc["initial"]) == "open", "The initial decision must be open.")
    check(
        all(
            isinstance(doc[k], list) and len(doc[k]) <= MAX_BANK
            for k in ("cuts", "blends")
        ),
        "Too many supporting witnesses.",
    )
    cuts = [cut_bank_entry(table, p) for p in doc["cuts"]]
    blends = [blend_bank_entry(table, p) for p in doc["blends"]]
    choices = subsets(table)
    result = {"options": len(choices), "scope": "One or two bounded readings"}
    for goal in ("reopen", "rule_out"):
        entry = doc[goal]
        witness = checked_example(table, entry, goal) if entry is not None else {}
        minimum = None
        for selection in choices:
            amount = sum(table.rows[i].cost for i in selection)
            if witness and amount >= witness["cost"]:
                minimum = witness["cost"]
                break
            impossible = (
                pass_excluded(cuts, selection)
                if goal == "reopen"
                else all(covered(blends, corner) for corner in corners(selection))
            )
            if not impossible:
                minimum = amount
                break
        if minimum is None:
            state = "excluded"
        elif not witness:
            state = "incomplete"
        else:
            state = "minimum" if minimum == witness["cost"] else "candidate"
        result[goal] = {"status": state, "lower_bound": minimum, **witness}
    return result
