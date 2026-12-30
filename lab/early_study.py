"""Compare the cost of resolving a failed library under partial measurement."""

import argparse
import hashlib
import json
import os
from collections import Counter
from fractions import Fraction
from pathlib import Path

from secondwind.early import Problem, decide
from secondwind.library import solve_library
from secondwind.partners import Group
from secondwind.purchases import lower_bounds, priority
from secondwind.schema import check
from secondwind.screenproof import verify

from .screen_inputs import ROOT, SOURCE, panels

STRATEGIES = (
    "proof",
    "order",
    "shuffle1",
    "shuffle2",
    "shuffle3",
    "error",
    "spread",
    "shared",
    "width",
)
BATCH = 4


def rank(problem, name, decision, case):
    # Never supply the hidden values or the complete result to this function.
    table = problem.table
    pending = table.open
    if name == "proof":
        return priority(problem, decision, BATCH)[1]
    if name == "order":
        return list(pending[:BATCH])
    if name.startswith("shuffle"):
        key = (name + "/" + case + "/").encode()
        return sorted(
            pending, key=lambda i: hashlib.sha256(key + table.rows[i].id.encode()).digest()
        )[:BATCH]
    scales = {g: Fraction(len(ids), max(budget, 1)) for g, ids, budget in problem.groups}

    def score(i):
        r = table.rows[i]
        v = problem.old[i]
        if name == "width":
            return (r.trial[1] - r.trial[0]) if r.trial else 0
        diff = {
            "error": sum(map(abs, v)),
            "spread": max(v) - min(v),
            "shared": max(min(v), -max(v), 0),
        }[name]
        return diff * scales[r.group]

    return sorted(pending, key=score, reverse=True)[:BATCH]


def check_full(table, actual):
    groups = []
    for g, ids, limit in table.groups():
        samples = [table.rows[i] for i in ids]
        residuals = [tuple(p - r.observed for p in (*r.old, actual[r.id])) for r in samples]
        groups.append(Group(g, limit, tuple(zip(*residuals, strict=True))))
    full = solve_library(tuple(groups))
    check(full.status != "undecided", "Complete-table check did not finish.")
    return "reopened" if full.status == "feasible" else "blocked"


def replay(case, table, truth, policy, prior):
    reveals = []
    trace = []
    steps = 0
    while True:
        problem = Problem(table)
        decision = decide(problem, prior=prior)
        if decision.state == "limit":
            return {
                "state": "limit",
                "revealed": len(table.rows),
                "steps": steps,
                "rows": reveals,
            }
        proof = decision.receipt(table)
        check(verify(table, proof) == decision.state, "Invalid proof.")
        if decision.state != "open":
            break
        bounds = lower_bounds(problem, decision)
        trace.append((len(reveals), bounds))
        picks = rank(problem, policy, decision, case)
        check(
            len(picks) == min(BATCH, len(table.open))
            and len(set(picks)) == len(picks) > 0
            and set(picks) <= set(table.open),
            "Invalid purchase batch.",
        )
        # Reveal exactly this batch. The complete data are consulted only here.
        updates = []
        for i in picks:
            key = table.rows[i].id
            v = truth[key]
            updates.append((key, (v, v)))
        reveals.extend(picks)
        table = table.update(updates)
        steps += 1
    key = "pass" if decision.state == "reopened" else "block"
    for paid, by_outcome in trace:
        if by_outcome[key] is not None:
            check(
                by_outcome[key]["count"] <= len(reveals) - paid,
                "Invalid acquisition lower bound.",
            )
    return {"state": decision.state, "revealed": len(reveals), "steps": steps, "rows": reveals}


def summary(records):
    eligible = [c for c in records if c["state"] != "already"]
    out = {
        "panels": len(records),
        "already": len(records) - len(eligible),
        "eligible": len(eligible),
        "rows": sum(c["rows"] for c in eligible),
        "answers": dict(Counter(c["state"] for c in eligible)),
        "policies": {},
    }
    for name in STRATEGIES:
        cases = [r["scores"][name] for r in eligible]
        out["policies"][name] = {
            "revealed": sum(c["revealed"] for c in cases),
            "early": sum(c["revealed"] < r["rows"] for c, r in zip(cases, eligible, strict=True)),
            "zero": sum(c["revealed"] == 0 for c in cases),
            "limit": sum(c["state"] == "limit" for c in cases),
        }
    return out


def run(stream, details):
    results = []
    for ix, (case, regime, table, actual) in enumerate(stream):
        prior = Problem(table).solve("old")
        check(prior.kind in ("block", "pass"), "Earlier library unresolved.")
        if prior.kind == "pass":
            item = {"case": case, "regime": regime, "state": "already", "rows": len(table.rows)}
        else:
            scores = {name: replay(case, table, actual, name, prior) for name in STRATEGIES}
            state = check_full(table, actual)
            check(
                all(p["state"] in ("limit", state) for p in scores.values()),
                "An early proof contradicted the complete library.",
            )
            item = {
                "case": case,
                "regime": regime,
                "rows": len(table.rows),
                "state": state,
                "scores": scores,
            }
        results.append(item)
        if ix % 16 == 0:
            print(ix, case, regime, flush=True)
    matrices = {}
    tasks = sorted({r["case"].split("/")[0] for r in results})
    for mode in ("missing", "coarse"):
        chosen = [c for c in results if c["regime"] == mode]
        groups = {
            task: summary([c for c in chosen if c["case"].split("/")[0] == task])
            for task in tasks
        }
        main = summary([c for c in chosen if not c["case"].startswith("co2_RM_8852/")])
        matrices[mode] = {"materials": main, "tasks": groups}
        print(mode, main, flush=True)
    # Store the decision transcripts and totals, never any source readings.
    return {"batch": BATCH, "inputs": details, "evaluations": matrices}, results


def write(path, obj):
    body = (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
    if path.exists():
        check(path.read_bytes() == body, "The result differs from " + path.name)
    else:
        with path.open("xb") as f:
            f.write(body)
    print(path.name, hashlib.sha256(body).hexdigest(), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--download", action="store_true")
    cmd.add_argument("--folder", type=Path, default=SOURCE)
    args = cmd.parse_args()
    info = {}
    result, records = run(panels(args.folder, args.download, info), info)
    scratch = ROOT / ".work/arrival"
    scratch.mkdir(exist_ok=True, parents=True)
    write(scratch / "traces.json", records)
    result["trace_sha256"] = hashlib.sha256((scratch / "traces.json").read_bytes()).hexdigest()
    write(ROOT / "results/arrival.json", result)
