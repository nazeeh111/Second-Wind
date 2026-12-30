"""Find low-cost opportunities for a decisive outcome before spending anything.

The search retains supporting tests and successful blends. Each is reused
across unrelated requests to avoid solving every combination from scratch.
"""

from copy import copy
from fractions import Fraction

from .designproof import (
    FORMAT,
    MAX_BANK,
    blend_bank_entry,
    corners,
    covered,
    cut_bank_entry,
    eligible,
    pass_excluded,
    subsets,
    verify_design,
)
from .early import Problem, decide
from .partial import plain
from .purchases import priority
from .schema import check


def optimistic_purchases(p, choices):
    # Select the minimum residual over readings we purchase and the maximum
    # over every untouched interval. Reversing a support pair interchanges
    # those two sign costs. This private problem never becomes an input panel.
    query = copy(p)
    query.bounds = [b if i in choices else b[::-1] for i, b in enumerate(p.bounds)]
    return query.solve("best")


def rounded_example(p, choices, w):
    check(w[-1] > 0, "An earlier-only blend should have settled the original study.")
    values = []
    for i in choices:
        offset = sum(x * a for x, a in zip(p.old[i], w[:-1], strict=True))
        best = p.table.rows[i].observed - round(Fraction(offset, w[-1]))
        a, b = p.table.rows[i].trial
        values.append(min(max(best, a), b))
    return values


def changed(table, choices, values):
    return table.update(
        [(table.rows[i].id, (x, x)) for i, x in zip(choices, values, strict=True)]
    )


def witness(table, choices, values, result):
    return {
        "readings": [
            [table.rows[i].id, plain(x)] for i, x in zip(choices, values, strict=True)
        ],
        "proof": result.receipt(),
    }


def design(table, *, limit=MAX_BANK):
    eligible(table)
    check(type(limit) is int and 0 <= limit <= MAX_BANK, "Invalid design search limit.")
    p = Problem(table)
    start = decide(p)
    check(start.state == "open", "Choose a table whose decision is open.")
    doc = {
        "format": FORMAT,
        "initial": start.receipt(table),
        "cuts": [start.worst.receipt()],
        "blends": [start.best.receipt()],
        "reopen": None,
        "rule_out": None,
    }
    cuts = [cut_bank_entry(table, doc["cuts"][0])]
    blends = [blend_bank_entry(table, doc["blends"][0])]
    steps = 0
    _, order = priority(p, start, len(table.open))
    for trial in subsets(table, order):
        if steps >= limit or (doc["reopen"] and doc["rule_out"]):
            break
        if doc["reopen"] is None and not pass_excluded(cuts, trial):
            steps += 1
            mixed = optimistic_purchases(p, trial)
            if mixed.kind == "block" and len(cuts) < MAX_BANK:
                # The same signs with worst endpoints on all rows can only
                # increase the entrant score. Verify as a global exclusion.
                item = mixed.receipt()
                cuts.append(cut_bank_entry(table, item))
                doc["cuts"].append(item)
            elif mixed.kind == "pass" and steps < limit:
                # A continuous witness may miss the decimal grid. Propose a
                # nearby point, then verify it. Never claim unattainability
                # when only this rounding step failed.
                values = rounded_example(p, trial, mixed.weights)
                real = changed(table, trial, values)
                steps += 1
                attempt = Problem(real).solve("worst", warm=(mixed.weights,))
                if attempt.kind == "pass":
                    doc["reopen"] = witness(table, trial, values, attempt)
        if doc["rule_out"] is not None:
            continue
        for corner in corners(trial):
            if steps >= limit or covered(blends, corner):
                continue
            values = [table.rows[i].trial[k] for i, k in corner]
            steps += 1
            best = Problem(changed(table, trial, values)).solve("best")
            if best.kind == "block":
                doc["rule_out"] = witness(table, trial, values, best)
                break
            if best.kind == "pass" and len(blends) < MAX_BANK:
                item = best.receipt()
                blends.append(blend_bank_entry(table, item))
                doc["blends"].append(item)
    output = verify_design(table, doc)
    output["additional_solves"] = steps
    return output, doc
