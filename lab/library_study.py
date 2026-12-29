"""Replay archived methods as arrivals and test whole-library impossibility proofs."""

import argparse
import os
from collections import Counter
from itertools import combinations
from pathlib import Path

from secondwind.library import margins, solve_library
from secondwind.partners import FailureMemory, Group

from .partner_study import (
    CACHE,
    DATA,
    FILES,
    ROOT,
    digest,
    encode,
    ensure,
    panel,
    save,
    series,
    source,
)


def select(groups, order):
    return tuple(Group(g.name, g.limit, tuple(g.errors[j] for j in order)) for g in groups)


def tested(groups):
    result = solve_library(groups)
    item = {"status": result.status, "rounds": result.steps}
    if result.status == "feasible":
        ensure(min(margins(groups, result.weights)) >= 0, "Invalid mixture.")
        item["weights"] = result.weights
    elif result.status == "blocked":
        item["support"] = result.support
        ensure(min(result.challenge.scores(groups)) > 0, "Invalid rejection.")
    return result, item


def new_mixture(groups, n, report):
    """Old library was impossible. Only teams containing the entrant can work."""
    if all(g.loss(n - 1) <= g.limit for g in groups):
        report["kind"] = "single"
        return
    memory = FailureMemory(tuple(str(i) for i in range(n)), groups)
    for k in range(n - 1):
        v = memory.solve(k, n - 1)
        if v.feasible:
            report["kind"] = "pair"
            report["pair"] = [k, str(v.midpoint)]
            return
    report["kind"] = "larger"
    for pair in combinations(range(n - 1), 2):
        ids = (*pair, n - 1)
        case = select(groups, ids)
        solution, receipt = tested(case)
        if solution.status == "feasible":
            report["three"] = [ids, receipt["weights"]]
            break


def block(data, order):
    current = select(data, order[:2])
    old, first = tested(current)
    facts = [first]
    for n in range(3, 9):
        # Fix the previous proof before looking at the next column.
        claim = None
        if old.status == "blocked":
            challenge = old.challenge
            old_floor = min(challenge.scores(current))
            new_score = challenge.scores(select(data, [order[n - 1]]))[0]
            claim = challenge.update(old_floor, new_score)
        current = select(data, order[:n])
        old, record = tested(current)
        if claim is not None:
            record["prior"] = claim
            ensure(
                not claim["excluded"] or old.status != "feasible",
                "An excluded team passed the full search.",
            )
            if old.status == "feasible":
                new_mixture(current, n, record)
        facts.append(record)
    return facts


def count(blocks):
    out = Counter(
        {
            "prefixes": 0,
            "blocked": 0,
            "feasible": 0,
            "undecided": 0,
            "arrivals": 0,
            "excluded": 0,
            "reopened": 0,
            "single": 0,
            "pair": 0,
            "larger": 0,
            "three": 0,
        }
    )
    for entries in blocks:
        for r in entries:
            out["prefixes"] += 1
            out[r["status"]] += 1
            if "prior" in r:
                out["arrivals"] += 1
                out["excluded"] += int(r["prior"]["excluded"])
            if "kind" in r:
                out["reopened"] += 1
                out[r["kind"]] += 1
                out["three"] += int("three" in r)
    return dict(out)


def run(folder):
    report = {}
    examples = []
    CACHE.mkdir(exist_ok=True, parents=True)
    for order in (list(range(8)), list(reversed(range(8)))):
        key = "forward" if order[0] == 0 else "reverse"
        market = {}
        joined = []
        for f in FILES["files"]:
            rows = series(source(f, folder))
            results = []
            for day in range(0, 728, 28):
                groups = panel(rows[day * 24 : (day + 28) * 24])
                rows_for_block = block(groups, order)
                for j, item in enumerate(rows_for_block, 2):
                    if item.get("kind") == "larger":
                        examples.append(
                            {
                                "order": key,
                                "market": f["id"],
                                "day": day,
                                "prefix": j,
                                "three": item.get("three"),
                            }
                        )
                results.append(rows_for_block)
            joined.extend(results)
            save(CACHE / f"library-{key}-{f['id']}.json", results)
            market[f["id"]] = count(results)
            print(key, f["id"], market[f["id"]], flush=True)
        report[key] = {
            "total": count(joined),
            "markets": market,
            "transcript_sha256": digest(encode(joined)),
        }
    report["larger"] = examples
    print("Receipt SHA-256", save(ROOT / "results/library.json", report))


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=DATA)
    run(cli.parse_args().folder)
