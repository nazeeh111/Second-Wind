"""Explore interacting readings on reconstructed, instrument-precision panels.

First run both modes of lab.arrival_audit. The private interchange produced
here is for a cross-language check, never part of the source release.
"""

import argparse
import json
import os
from collections import Counter
from fractions import Fraction
from itertools import product
from math import ceil, floor
from pathlib import Path

from secondwind.early import Problem, decide
from secondwind.journal import canonical, fingerprint
from secondwind.partial import interval, read_panel
from secondwind.purchases import priority
from secondwind.regionproof import verify_region
from secondwind.regions import points, region
from secondwind.schema import check
from secondwind.screenproof import verify
from secondwind.thresholds import threshold

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".work/arrival"


def contains(poly, x, y):
    if not poly:
        return False
    if not (
        min(a for a, _ in poly) <= x <= max(a for a, _ in poly)
        and min(b for _, b in poly) <= y <= max(b for _, b in poly)
    ):
        return False
    return all(
        (q[0] - p[0]) * (y - p[1]) >= (q[1] - p[1]) * (x - p[0])
        for p, q in zip(poly, poly[1:] + poly[:1], strict=True)
    )


def grid_point(poly):
    if not poly:
        return False
    center = [sum(c, Fraction(0)) / len(poly) for c in zip(*poly, strict=True)]
    for a, b in [center, *poly]:
        if any(
            contains(poly, x, y)
            for x, y in product({floor(a), ceil(a)}, {floor(b), ceil(b)})
        ):
            return True
    return None


def weak(table, i, initial):
    doc = {**initial, "question": threshold(Problem(table), i)}
    verify(table, doc)
    possible = doc["question"]["possible"]
    necessary = doc["question"]["guaranteed"]
    if "limit" in (possible["kind"], necessary["kind"]):
        return None
    return (
        necessary["kind"] == "empty"
        and possible["kind"] == "range"
        and (int(possible["low"]), int(possible["high"])) == table.rows[i].trial
    )


def evaluate(input_row, group, tally, out):
    table = read_panel(input_row["csv"])
    truth = input_row["actual"]
    known = input_row["expected"]
    problem = Problem(table)
    d = decide(problem)
    tally[d.state] += 1
    if d.state != "open":
        check(d.state == known["state"], "Initial screen and complete table disagree.")
        return
    digest = d.receipt(table)
    verify(table, digest)
    indices = priority(problem, d, 2)[1]
    check(indices == known["scores"]["proof"]["rows"][:2], "The earlier order changed.")
    ids = [table.rows[k].id for k in indices]
    doc = region(table, ids, initial=digest)
    if doc is None:
        tally["limit"] += 1
        return
    possible = points(doc["possible"])
    guaranteed = points(doc["guaranteed"])
    if not possible or not guaranteed:
        tally["no_guarantee"] += 1
    alone = [weak(table, k, digest) for k in indices]
    if None in alone:
        tally["individual_limit"] += 1
    elif all(alone):
        tally["both_always_open_alone"] += 1
        cut = any(
            not contains(possible, x, y)
            for x, y in product(*(table.rows[i].trial for i in indices))
        )
        witness = grid_point(guaranteed)
        if cut or witness:
            tally["potential_joint_only"] += 1
            tally["potential_rejection"] += int(cut)
            tally["potential_pass"] += int(bool(witness))
        elif witness is None:
            tally["unresolved_grid"] += 1
    # Access the two actual readings only after the map and individual
    # windows are frozen. Each direct decision also has to verify.
    results = [interval(truth[i]) for i in indices]
    values = [r[0] for r in results]
    predicted = (
        "reopened"
        if contains(guaranteed, *values)
        else "open"
        if contains(possible, *values)
        else "blocked"
    )
    changes = list(zip(ids, results, strict=True))

    def after(readings):
        update = table.update(readings)
        answer = decide(Problem(update))
        check(answer.state != "limit", "Direct comparison inconclusive.")
        return verify(update, answer.receipt(update))

    individual = [after([item]) for item in changes]
    actual = after(changes)
    check(
        actual == predicted and actual in ("open", known["state"]), "Decision conflict."
    )
    tally["checked"] += 1
    tally["pair_" + actual] += 1
    joint = actual != "open" and individual == ["open", "open"]
    if joint:
        tally["both_needed_at_actual_readings"] += 1
        tally["joint_" + actual] += 1
    record = {
        "group": group,
        "name": known["case"],
        "csv": input_row["csv"],
        "indices": indices,
        "values": values,
        "result": predicted,
        "joint": joint,
        "both_weak": all(alone),
        "shape": {
            k: [p["at"] for p in doc[k]["vertices"]] for k in ("possible", "guaranteed")
        },
    }
    out.write(canonical(record) + "\n")


def study():
    scores = {
        "materials": Counter(),
        "interlaboratory": Counter(),
        "competitor": Counter(),
    }
    path = PRIVATE / "maps.jsonl"
    with path.open("w") as out:
        for prefix in ("", "transfer-"):
            with (PRIVATE / (prefix + "browser.jsonl")).open() as records:
                for item in map(json.loads, records):
                    meta = item["expected"]
                    if meta["regime"] != "coarse":
                        continue
                    group = (
                        "competitor"
                        if prefix
                        else "interlaboratory"
                        if meta["case"].startswith("co2_RM_8852/")
                        else "materials"
                    )
                    evaluate(item, group, scores[group], out)
    for key, n in (("competitor", 512), ("interlaboratory", 12), ("materials", 102)):
        check(
            sum(scores[key][k] for k in ("open", "already", "reopened", "blocked"))
            == n,
            "Missing a panel.",
        )
    details = list(map(json.loads, path.read_text().splitlines()))
    states = {k: dict(sorted(d.items())) for k, d in scores.items()}
    joint = [r["name"] for r in details if r["joint"]]
    result = {
        "counts": states,
        "joint_at_observed_readings": joint,
        "trace_digest": fingerprint(details),
    }
    dest = ROOT / "results/regions.json"
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print(states)
    print(len(joint), "joint-only outcomes.", fingerprint(details))


def recheck_browser():
    n = 0
    with (
        (PRIVATE / "maps.jsonl").open() as source,
        (PRIVATE / "map-proofs.jsonl").open() as proofs,
    ):
        for line, proof in zip(source, proofs, strict=True):
            item = json.loads(line)
            verify_region(read_panel(item["csv"]), json.loads(proof))
            n += 1
    expected = json.loads((ROOT / "results/regions.json").read_text())
    check(
        n == sum(s["checked"] for s in expected["counts"].values()),
        "Missing a certificate.",
    )
    print("Verified", n, "browser maps using every pair of supporting lines.")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-browser", action="store_true")
    if parser.parse_args().verify_browser:
        recheck_browser()
    else:
        study()
