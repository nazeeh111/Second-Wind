"""Post-result stress tests. Report all new baselines and all measured channels."""

import csv
import json
from collections import Counter
from math import ceil
from statistics import fmean, pstdev

from secondwind.triage import FEATURES, MISSING, features, priority, signature

from .followup import OUTPUT, confirmation
from .triage import dev_data, labels


def summary(rows, k):
    def calc(rank):
        ordered = sorted(rows, key=rank)[:k]
        return dict(
            repaired=sum(x["y"][0] for x in ordered),
            interaction=sum(x["y"][1] for x in ordered),
            by_channel=dict(Counter(x["channel"] for x in ordered)),
        )

    out = {"n": len(rows), "slots": k, "total_interactions": sum(x["y"][1] for x in rows)}
    for name in (
        "repair",
        "interaction",
        "smallest_miss",
        "frozen_interaction",
        "nearest",
        "short",
        "one_feature",
        "engineering",
        "channel_only",
        "by_gaps",
        "near_limit",
    ):
        out[name] = calc(lambda x: (-x["scores"][name], x["sig"]))
    return out


def best_stump(rows):
    best = None
    for j in range(len(rows[0][0])):
        sorted_rows = sorted((x[j], y) for x, y in rows)
        total = sum(y for v, y in sorted_rows)
        n = len(sorted_rows)
        wins = 0
        for a in range(1, n):
            wins += sorted_rows[a - 1][1]
            if sorted_rows[a - 1][0] == sorted_rows[a][0] or min(a, n - a) < 10:
                continue
            purity = wins**2 / a + (total - wins) ** 2 / (n - a)
            candidate = purity, j, sorted_rows[a - 1][0], wins / a, (total - wins) / (n - a)
            if best is None or candidate[0] > best[0]:
                best = candidate
    return best


def run():
    training = dev_data()
    train = [(features(w, r["old"]), labels(r)[1]) for w, r in training]
    means = [fmean(col) for col in zip(*(x for x, y in train))]
    spreads = [pstdev(col) or 1 for col in zip(*(x for x, y in train))]
    norm = lambda x: [(v - m) / s for v, m, s in zip(x, means, spreads)]
    standardized = [(norm(x), truth) for x, truth in train]
    _, feature, bound, left, right = best_stump(train)
    short = [FEATURES.index(k) for k in ("old_minimum", "gaps", "divisor")]
    with (OUTPUT / "triage.csv").open(newline="") as f:
        complete = {(r["site"], r["channel"], int(r["packet"])): r for r in csv.DictReader(f)}
    with (OUTPUT / "followup.csv").open(newline="") as f:
        development = [
            r for r in csv.DictReader(f) if r["split"] == "development" and int(r["missing"])
        ]
    frequency = Counter(r["channel"] for r in development)
    success = Counter(
        r["channel"]
        for r in development
        if int(r["joint"]) <= 96 < min(int(r["position"]), int(r["scale"]))
    )
    rows = []
    for site, c, i, w in confirmation():
        record = complete.get((site, c, i))
        if not record:
            continue
        old = int(record["old"])
        sig = signature(w)
        if sig != record["signature"]:
            raise RuntimeError("Wrong source order.")
        results = priority(w, old)
        if any(results[k] != float(record[k]) for k in ("repair", "interaction")):
            raise RuntimeError("Priority differs from recorded order")
        x = features(w, old)
        z = norm(x)
        scores = {
            k: float(record[k])
            for k in ("repair", "interaction", "smallest_miss", "frozen_interaction")
        }
        for key, which in (("nearest", range(len(z))), ("short", short)):
            # Sort by distance and development order. Never use the label as a tie breaker.
            nearest = sorted(standardized, key=lambda a: sum((a[0][j] - z[j]) ** 2 for j in which))[
                :9
            ]
            scores[key] = fmean(label for v, label in nearest)
        scores["one_feature"] = left if x[feature] <= bound else right
        scores["engineering"] = -x[FEATURES.index("rough_cost")]
        scores["channel_only"] = success[c] / frequency[c] if frequency[c] else 0
        scores["by_gaps"] = w.count(MISSING)
        scores["near_limit"] = -abs(x[FEATURES.index("rough_cost")] - 96)
        rows.append(
            dict(
                sig=sig,
                channel=c,
                site=site,
                scores=scores,
                y=[int(record["actual_repair"]), int(record["actual_interaction"])],
            )
        )
    groups = {}
    for c in sorted({r["channel"] for r in rows}):
        subset = [r for r in rows if r["channel"] == c]
        groups[c] = summary(subset, ceil(len(subset) * 0.1))
    output = {
        "stump_feature": FEATURES[feature],
        "threshold": bound,
        "all": summary(rows, ceil(len(rows) * 0.1)),
        "by_channel": groups,
    }
    print("stump", output["stump_feature"], bound)
    print({k: v["interaction"] for k, v in output["all"].items() if isinstance(v, dict)})
    (OUTPUT / "stress.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    run()
