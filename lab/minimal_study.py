"""Test minimum team sizes on archived forecast panels. See docs/minimal-plan.md."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from secondwind.library import solve_library
from secondwind.minimum import minimum_team, replay_proof, restrict
from secondwind.partners import Group

from .partner_study import (
    CACHE,
    DATA,
    FILES,
    ROOT,
    digest,
    encode,
    panel,
    save,
    series,
    source,
)

STRESS = (2, 1000, 10000)


def adjust(groups, delta):
    return tuple(Group(g.name, g.limit + g.count * delta, g.errors) for g in groups)


def solve(groups, limit=None):
    finding = minimum_team(groups, max_members=limit)
    if finding.finding.status != "undecided":
        replay_proof(groups, finding.record())
    return finding.record()


def stress(groups, k, delta):
    relaxed = adjust(groups, delta)
    old = solve_library(restrict(relaxed, range(len(groups[0].errors) - 1)))
    out = {"before": old.status, "support": old.support, "weights": old.weights}
    if old.status != "blocked":
        out["stable"] = False
        return out
    loose = solve(relaxed, k)
    out["relaxed"] = loose
    if loose["status"] != "feasible" or len(loose["members"]) != k:
        out["stable"] = False
        return out
    strict = solve(adjust(groups, -delta), k)
    out["strict"] = strict
    out["stable"] = strict["status"] == "feasible" and len(strict["members"]) == k
    return out


def run(folder):
    cases = json.loads((ROOT / "results/library.json").read_bytes())["larger"]
    detailed = []
    summary = []
    full = Counter()
    for f in FILES["files"]:
        rows = series(source(f, folder))
        for day in range(0, 728, 28):
            groups = panel(rows[day * 24 : (day + 28) * 24])
            records = {
                "market": f["id"],
                "day": day,
                "full": solve(restrict(groups, range(8))),
                "changes": [],
            }
            outcome = records["full"]
            full[
                str(len(outcome["members"]))
                if outcome["status"] == "feasible"
                else outcome["status"]
            ] += 1
            for case in cases:
                if case["market"] != f["id"] or case["day"] != day:
                    continue
                order = list(range(8)) if case["order"] == "forward" else list(range(7, -1, -1))
                ids = order[: case["prefix"]]
                active = restrict(groups, ids)
                proof = solve(active)
                n = len(proof["members"])
                item = {
                    "market": f["id"],
                    "day": day,
                    "order": case["order"],
                    "prefix": len(ids),
                    "minimum": n or None,
                    "methods": [ids[i] for i in proof["members"]],
                    "stable": [],
                }
                more = {"nominal": proof, "shifts": {}}
                if n:
                    for delta in STRESS:
                        result = stress(active, n, delta)
                        more["shifts"][str(delta)] = result
                        if result["stable"]:
                            item["stable"].append(delta)
                records["changes"].append({**item, **more})
                summary.append(item)
            detailed.append(records)
        print(f["id"], dict(full), len(summary), flush=True)
    save(CACHE / "minima.json", detailed)
    output = {"full": dict(full), "changes": summary, "proof_sha256": digest(encode(detailed))}
    print("Receipt", save(ROOT / "results/minima.json", output))
    for order in ("forward", "reverse"):
        rows = [x for x in summary if x["order"] == order]
        print(
            order,
            dict(Counter(x["minimum"] for x in rows)),
            {d: sum(d in row["stable"] for row in rows) for d in STRESS},
        )


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=DATA)
    run(cli.parse_args().folder)
