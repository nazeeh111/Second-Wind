"""Independent arithmetic and lineage checks over saved decisions. No model inference."""

import csv
import json
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil
from pathlib import Path
from struct import iter_unpack

ROOT = Path(__file__).resolve().parents[1]


def check(condition, why):
    if not condition:
        raise ValueError(why)


def read(path):
    return json.loads((ROOT / path).read_text())


def table(name):
    with (ROOT / "results" / name).open(newline="") as f:
        return list(csv.DictReader(f))


def validate_first():
    m = read("results/metrics.json")
    for name, digest in m["weights"].items():
        check(
            sha256((ROOT / "secondwind/data/models" / (name + ".json")).read_bytes()).hexdigest()
            == digest,
            "Model mismatch",
        )
    stream = (ROOT / "inputs/test.i16").read_bytes()
    check(sha256(stream).hexdigest() == m["payload"], "Payload mismatch")
    decisions = table("decisions.csv")
    unique = {(r["site"], r["channel"], r["index"], r["shuffled"]) for r in decisions}
    check(len(unique) == len(decisions) == 4352, "Repeated or missing packets")
    check(len(stream) == 2176 * 256, "Unexpected test input size")
    cols = decisions[0].keys()
    singles = [k for k in cols if k.startswith("single.")]
    joint = [k for k in cols if k.startswith("joint.")]
    est = [k for k in cols if k.startswith("estimate.")]
    check(len(singles) == 10 and len(joint) == len(est) == 20, "Method count")
    regular = [r for r in decisions if r["shuffled"] == "0"]
    for r, w in zip(regular, iter_unpack("<128h", stream), strict=True):
        check(int(r["missing"]) == w.count(-32768), "Missing count disagrees with raw packet")
    for r in decisions:
        estimates = [float(r[k]) for k in est]
        check(int(r["interaction"]) == estimates.index(min(estimates)), "Unexplained decision")
    unresolved = {}
    for reference in [*m["by_budget"], m["primary"], m["shuffled"]]:
        shuffled = int(reference is m["shuffled"])
        cap = reference["budget"]
        eligible = [
            r
            for r in decisions
            if int(r["shuffled"]) == shuffled and min(int(r[k]) for k in singles) > cap
        ]
        fixed = {"First difference → Rice coding": 3, "First difference → Block packing": 2}[
            reference["fixed_pair"]
        ]
        check(len(eligible) == reference["stranded"], "Wrong denominator")
        scores = Counter()
        for row in eligible:
            sizes = [int(row[k]) for k in joint]
            if not shuffled and cap == 96 and min(sizes) > cap:
                unresolved[row["site"], row["channel"], int(row["index"])] = min(
                    *sizes, *(int(row[k]) for k in singles)
                )
            for k in ["interaction", "signal", "prefix", "add"]:
                scores[k] += int(sizes[int(row[k])] <= cap)
            scores["fixed"] += sizes[fixed] <= cap
            scores["oracle"] += min(sizes) <= cap
            scores["uniform"] += sum(x <= cap for x in sizes) / len(sizes)
        for k, out in reference["scores"].items():
            check(abs(scores[k] - out["hits"]) < 0.0001, "Unexpected first-try hit count " + k)
            check(round(scores[k] / len(eligible), 6) == out["rate"], "Incorrect rate " + k)
        check(reference["recoverable"] == scores["oracle"], "Wrong search ceiling")
    return unresolved


def validate_follow(unresolved):
    m = read("results/followup.json")
    payload = (ROOT / "inputs/confirmation.i16").read_bytes()
    check(sha256(payload).hexdigest() == m["confirmation_input"], "Confirmation data drift")
    check(len(payload) == 4352 * 256, "Confirmation input count")
    rows = table("followup.csv")
    check(
        len(rows) == len({(r["split"], r["site"], r["channel"], r["index"]) for r in rows}),
        "Duplicate followup row",
    )
    earlier = {
        (r["site"], r["channel"], int(r["index"])): int(r["old"])
        for r in rows
        if r["split"] == "development"
    }
    check(earlier == unresolved, "Wrong development cases or old minima")
    joint = defaultdict(Counter)
    for split in ("development", "confirmation"):
        subset = [r for r in rows if r["split"] == split]
        check(len(subset) == m[split]["unresolved"], "Wrong eligibility")
        for name, gaps in (("gaps", True), ("complete", False)):
            part = [r for r in subset if (int(r["missing"]) > 0) == gaps]
            hits = Counter()
            for r in part:
                a, b, ab, old, first, fixed, always = map(
                    int,
                    (
                        r[k]
                        for k in ("position", "scale", "joint", "old", "first", "fixed", "always")
                    ),
                )
                check(
                    old > 96 and min(a, b, ab) <= first and ab <= min(fixed, always),
                    "Impossible minima",
                )
                hits["positions"] += a <= 96
                hits["scale"] += b <= 96
                hits["both"] += ab <= 96
                hits["possible"] += min(a, b, ab) <= 96
                hits["none"] += min(a, b, ab) > 96
                hits["joint_only"] += ab <= 96 < min(a, b)
                hits["first"] += first <= 96
                hits["always"] += always <= 96
                hits["fixed"] += fixed <= 96
                if ab <= 96 < min(a, b):
                    # Interaction in bytes beyond additive savings at the arm minima.
                    delta = a + b - old - ab
                    joint[split]["above" if delta > 0 else "below" if delta < 0 else "equal"] += 1
            ref = m[split][name]
            check(ref["n"] == len(part), "Wrong group size")
            for k, v in hits.items():
                check(ref[k] == v, "Follow-up mismatch " + k)
    return {k: dict(v) for k, v in joint.items()}


def validate_triage():
    rows = table("triage.csv")
    total = read("results/triage.json")
    check(
        total["model"]
        == sha256((ROOT / "secondwind/data/models/priorities.json").read_bytes()).hexdigest(),
        "Triage weights differ",
    )
    follow = {
        (r["site"], r["channel"], r["index"]): r
        for r in table("followup.csv")
        if r["split"] == "confirmation" and int(r["missing"]) > 0
    }
    check(len(rows) + total["seen_in_development"] == len(follow), "Missing test rows")
    check(
        len({(r["site"], r["channel"], r["packet"]) for r in rows}) == len(rows),
        "Repeated allocation row",
    )
    for row in rows:
        ref = follow[row["site"], row["channel"], row["packet"]]
        check(int(row["actual_repair"]) == (int(ref["always"]) <= 96), "Wrong repair label")
        check(
            int(row["actual_interaction"])
            == (int(ref["joint"]) <= 96 < min(int(ref["position"]), int(ref["scale"]))),
            "Wrong interaction label",
        )
    for pct, stats in total["budgets"].items():
        n = ceil(int(pct) * len(rows) / 100)
        check(stats["slots"] == n, "Wrong budget")
        for score, data in stats["methods"].items():
            order = sorted(
                rows,
                key=lambda r: (
                    -float(r[score]),
                    int(r["old"]) if score == "scale_first" else 0,
                    r["signature"],
                ),
            )
            for task in ("repair", "interaction"):
                wins = sum(int(r["actual_" + task]) for r in order[:n])
                check(
                    wins == data["hits"][task] and n - wins == data["misses"][task],
                    "Wrong selected outcomes",
                )
    return dict(n=len(rows), distinct=len({r["signature"] for r in rows}))


def main():
    misses = validate_first()
    print("Original rows and all budget totals verified. Unresolved", len(misses))
    interaction = validate_follow(misses)
    allocation = validate_triage()
    result = {
        "original_unresolved": len(misses),
        "joint_only_relative_to_additivity": interaction,
        "allocation": allocation,
    }
    print(result)
    (ROOT / "results/audit.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
