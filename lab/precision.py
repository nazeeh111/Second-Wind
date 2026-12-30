"""Recheck eight selected outcomes at the original printed precision.

Run with --download to fetch missing pinned inputs or --folder for an
offline source archive. Individual source readings stay in local memory.
"""

import argparse
import json
import os
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cached_property
from hashlib import sha256
from pathlib import Path

from secondwind.design import design, optimistic_purchases
from secondwind.designproof import cut_bank_entry, pass_excluded, verify_design
from secondwind.early import Problem, decide
from secondwind.journal import fingerprint
from secondwind.partial import Panel, Row
from secondwind.purchases import priority
from secondwind.schema import check
from secondwind.screenproof import certify, verify

from .screen_inputs import ROOT, SOURCE, prepare, readings


def read(file):
    return json.loads((ROOT / file).read_text())


def tasks(name):
    return read(f"docs/{name}-sources.json")["tasks"]


def winners():
    saved = read("results/designs.json")
    return [
        (kind, case)
        for kind in ("materials", "competitor")
        for case in saved[kind]["actual_joint_examples"]
        if case["outcome"] == "reopened"
    ]


def raw(item, folder, download):
    y, names, by = readings(item, folder, download)
    check(
        len(names) == 6 and all(set(v) == set(y) for v in by.values()),
        "Unaligned inputs.",
    )
    return {
        key: tuple(Fraction(str(v)) for v in (obs, *(by[k][key] for k in names)))
        for key, obs in y.items()
    }


def order_v1(keys):
    return sorted(
        keys, key=lambda k: sha256(("wind-evaluation/1/" + k).encode()).digest()
    )


def previous_ids(folder, download):
    known = set()
    for task in tasks("arrival"):
        y, _, _ = readings(task, folder, download)
        size = min(3, len(y) // 40) * 40
        known.update(order_v1(y)[:size])
    check(len(known) == 544, "Earlier exclusion set changed.")
    return known


def steps(t, truth, observed):
    for _ in range(0, observed, 4):
        p = Problem(t)
        d = decide(p)
        check(verify(t, d.receipt(t)) == "open", "A prior decision has changed.")
        ids = priority(p, d, 4)[1]
        t = t.update([(t.rows[k].id, (truth[t.rows[k].id],) * 2) for k in ids])
    return t


@dataclass
class Reconstructed:
    panel: str
    table: Panel
    truth: dict
    source: dict
    names: tuple
    control: str | None
    receipt: dict
    requested: list

    @cached_property
    def observed(self):
        return self.table.update([(k, (self.truth[k],) * 2) for k in self.requested])

    @cached_property
    def recipe(self):
        result = decide(Problem(self.observed))
        check(
            verify(self.observed, result.receipt(self.observed)) == "reopened",
            "Archived readings did not reopen the exact rounded panel.",
        )
        return result.worst.weights


def reconstruct(kind, case, folder, download=False, used=None):
    key, number, entrant = case["panel"].split("/")
    j = int(number)
    target = kind == "competitor"
    info = next(
        t for t in tasks("transfer" if target else "arrival") if t["property"] == key
    )
    data = raw(info, folder, download)
    names = tuple(m["name"] for m in info["models"])
    ix = names.index(entrant)
    check(ix >= 3, "Selection has changed.")
    ctrl = names[(4, 5, 3)[ix - 3]] if target else None
    if target:
        if used is None:
            used = previous_ids(folder, download)
        order = sorted(
            set(data) - used,
            key=lambda k: sha256(f"wind-replay/2/{key}/{k}".encode()).digest(),
        )
        check(j % 6 == ix, "Incorrect rotation.")
    else:
        order = order_v1(data)
    ids = order[j * 40 : j * 40 + 40]
    check(len(ids) == 40, "Incomplete source panel.")
    # The original predeclared six-decimal challenge used ties to even.
    rounded = {k: tuple(round(v * 1000000) for v in data[k]) for k in ids}
    lower = set(sorted(ids, key=lambda k: (rounded[k][0], k))[:20])
    records = [
        (
            k,
            "All" if target else ("lower" if k in lower else "upper"),
            rounded[k][0],
            rounded[k][1:],
        )
        for k in ids
    ]
    rows, truth = prepare(records, (0, 1, 2), ix)
    if target:
        rows = [replace(r, target=rounded[r.id][1 + names.index(ctrl)]) for r in rows]
    table = Panel(
        (*names[:3], entrant), "reference" if target else "budget", tuple(rows)
    )
    table = steps(table, truth, case["prior_readings"])
    _, proof = design(table)
    quote = verify_design(table, proof)["reopen"]
    check(
        quote["status"] == "minimum" and quote["cost"] == 2,
        "The two-reading minimum changed.",
    )
    return Reconstructed(
        case["panel"], table, truth, data, names, ctrl, proof, quote["cases"]
    )


@dataclass
class Exact:
    # A read-only audit view in arbitrary integer units. The application keeps
    # its standard panel limits. This private view is never a serialized input.
    rows: tuple
    methods: tuple
    target: str

    def groups(self):
        by = {}
        for i, r in enumerate(self.rows):
            by.setdefault(r.group, []).append(i)
        return tuple(
            (k, tuple(idx), sum(self.rows[i].allowance(self.target) for i in idx))
            for k, idx in by.items()
        )

    @property
    def open(self):
        return tuple(i for i, r in enumerate(self.rows) if not r.fixed)


def assign_budget(rows):
    for name in sorted({r.group for r in rows}):
        members = [i for i, r in enumerate(rows) if r.group == name]
        best = min(
            sum(abs(rows[i].observed - rows[i].old[k]) for i in members)
            for k in range(3)
        )
        check(best % 10 == 0, "Exact challenge requires a larger common scale.")
        amount, extra = divmod(best * 9 // 10, len(members))
        for j, i in enumerate(members):
            rows[i] = replace(rows[i], target=amount + int(j < extra))


def exact(case):
    from math import lcm

    digits = 10 * lcm(
        2000000, *(v.denominator for row in case.source.values() for v in row)
    )
    delta = digits // 2000000
    names = case.names
    member = names.index(case.table.methods[-1])
    columns = {}
    for key, values in case.source.items():
        observed, *scores = (int(v * digits) for v in values)
        columns[key] = Row(
            key,
            "All",
            observed,
            scores[names.index(case.control)] if case.control else 0,
            tuple(scores[:3]),
            (scores[member],) * 2,
        )
    ids = set()
    initial = []
    truth = {}
    for r in case.table.rows:
        ids.add(r.id)
        source = columns[r.id]
        truth[r.id] = source.trial[0]
        lo, hi = r.trial
        a, b = (2 * lo - 1) * delta, (2 * hi + 1) * delta
        check(a <= truth[r.id] <= b, "Original reading outside rounded cell.")
        initial.append(
            replace(source, group=r.group, trial=source.trial if r.fixed else (a, b))
        )
    other = [columns[k] for k in sorted(set(columns) - ids)]
    if not case.control:
        other.sort(key=lambda row: (row.observed, row.id))
        other = [
            replace(r, group="lower" if j < len(other) // 2 else "upper")
            for j, r in enumerate(other)
        ]
        assign_budget(initial)
        assign_budget(other)

    def table(rows):
        return Exact(tuple(rows), case.table.methods, case.table.target)

    def fix(names):
        return table(
            [
                replace(r, trial=(truth[r.id],) * 2) if r.id in names else r
                for r in initial
            ]
        )

    return (
        table(initial),
        [fix({k}) for k in case.requested],
        fix(case.requested),
        fix(ids),
        table(other),
        digits,
    )


def margins(table, weights):
    mass = sum(weights)
    output = {}
    for group, idx, budget in table.groups():
        total = 0
        for i in idx:
            row = table.rows[i]
            rest = (
                sum(a * x for a, x in zip(weights[:-1], row.old, strict=True))
                - mass * row.observed
            )
            total += max(abs(rest + weights[-1] * v) for v in row.trial)
        output[group] = Fraction(mass * budget - total, mass * len(idx))
    return output


def fits(table, w):
    return min(margins(table, w).values()) >= 0


def exact_status(t):
    d = decide(Problem(t))
    check(
        d.prior.kind == "block" and d.state in ("reopened", "open"),
        "Unexpected audit decision.",
    )
    certify(t, d.prior.receipt(), "old", "block")
    certify(t, d.best.receipt(), "best", "pass")
    certify(t, d.worst.receipt(), "worst", d.worst.kind)
    return d.state


def all_singles_excluded(t):
    p = Problem(t)
    for i in t.open:
        test = optimistic_purchases(p, (i,))
        if test.kind != "block":
            return False
        cut = cut_bank_entry(t, test.receipt())
        check(pass_excluded([cut], (i,)), "Inequality did not exclude the singleton.")
    return True


def small(table):
    # Enumerate all compositions. Reject as soon as even a partial sum
    # exceeds the group's threshold.
    data = []
    for _, ids, limit in table.groups():
        rows = []
        for i in ids:
            r = table.rows[i]
            a, b, c = (x - r.observed for x in r.old)
            u, v = (x - r.observed for x in r.trial)
            rows.append((a, b, c, u, v))
        rows.sort(key=lambda r: -sum(map(abs, r)))
        data.append((rows, limit))

    def works(a, b, c, d, total):
        for rows, limit in data:
            slack = limit * total
            for u, v, w, x, y in rows:
                z = a * u + b * v + c * w
                slack -= max(abs(z + d * x), abs(z + d * y))
                if slack < 0:
                    return False
        return True

    for total in range(1, 33):
        for a in range(total + 1):
            for b in range(total + 1 - a):
                for c in range(total + 1 - a - b):
                    d = total - a - b - c
                    if works(a, b, c, d, total):
                        check(fits(table, (a, b, c, d)), "Rounded recipe audit failed.")
                        return (a, b, c, d)
    return None


def audit(case):
    w = case.recipe
    simple = small(case.observed)
    t, singles, both, full, other, scale = exact(case)
    check(
        exact_status(t) == "open" and fits(case.observed, w), "Original panel changed."
    )
    fixed = fits(both, w)
    joint = exact_status(both)
    contenders = {
        name: tuple(int(k == i) for k in range(4)) for i, name in enumerate(t.methods)
    }
    contenders.update(equal=(1, 1, 1, 1), frozen=w)
    if simple:
        contenders["simple"] = simple
    return {
        "case": case.panel,
        "panel": case.table.identity(),
        "ids": case.requested,
        "known_before": 40 - len(t.open),
        "earlier_library": "blocked",
        "individual": [exact_status(s) for s in singles],
        "every_single_excluded": all_singles_excluded(t),
        "joint": joint,
        "frozen_interval_pass": fixed,
        "frozen_complete_pass": fits(full, w),
        "frozen_complete_margin": {
            k: str(v / scale) for k, v in margins(full, w).items()
        },
        "simple_weights": simple,
        "simple_interval_pass": fits(both, simple) if simple else None,
        "other_rows": len(other.rows),
        "other_pass": {name: fits(other, vec) for name, vec in contenders.items()},
        "other_frozen_margin": {
            k: str(v / scale) for k, v in margins(other, w).items()
        },
    }


def run(folder, download):
    items = winners()
    check(len(items) == 8, "The list of selected stages changed.")
    previous = previous_ids(folder, download)
    result = []
    cache = ROOT / ".work/arrival/designs.jsonl"
    reference = {}
    if cache.exists():
        entries = [json.loads(line) for line in cache.read_text().splitlines()]
        check(
            fingerprint(entries) == read("results/designs.json")["trace_digest"],
            "Changed design trace.",
        )
        reference = {(e["name"], e["round"] * 4): e["proof"] for e in entries}
    for kind, selection in items:
        example = reconstruct(kind, selection, folder, download, previous)
        if reference:
            check(
                example.receipt
                == reference[example.panel, selection["prior_readings"]],
                "Study identity changed.",
            )
        row = audit(example)
        print(
            row["case"],
            row["joint"],
            "frozen robust",
            row["frozen_interval_pass"],
            "complete",
            row["frozen_complete_pass"],
            "all singles excluded",
            row["every_single_excluded"],
            "disjoint",
            row["other_pass"],
            flush=True,
        )
        result.append(row)
    dest = ROOT / "results/precision.json"
    doc = {"cases": result}
    if dest.exists():
        check(
            json.loads(dest.read_text()) == json.loads(json.dumps(doc)),
            "Audit differs from the saved values.",
        )
        print("Verified", len(result), "cases.")
    else:
        with dest.open("x") as f:
            json.dump(doc, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=SOURCE)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    run(args.folder, args.download)
