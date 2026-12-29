"""Independently check every four-method result at original decimal precision.

Run python3 -B -m lab.verify_four --download in a checkout with network access,
or point --folder at the original two CSVs. No solver imports or fitting.
"""

import argparse
import csv
import hashlib
import io
import json
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".work/partners/data"
BASE = "https://raw.githubusercontent.com/jeslago/epftoolbox/47d6e0629f65ebd19d3c12cb5689dbad0c2ea078/forecasts/"
INPUTS = {
    "FR": "671d65842180fd7fc0f603eca6281f4ddc581983cbfb4991e97e291d5d88ab08",
    "PJM": "35c4ce9426dfd43857c8067e86f746c22ad3ab3e45b88a691fbf4cb49b13e998",
}
METHODS = ["DNN 1", "DNN 2", "DNN 3", "DNN 4", "LEAR 56", "LEAR 84", "LEAR 1092", "LEAR 1456"]
EXPECTED = [("FR", 308, 5), ("FR", 504, 5), ("PJM", 252, 6)]


def check(ok):
    if not ok:
        raise ValueError("Invalid source, mixture or incomplete proof.")


def load(folder, tag, download):
    filename = f"Forecasts_{tag}_DNN_LEAR_ensembles.csv"
    path = folder / filename
    if path.exists():
        raw = path.read_bytes()
    else:
        if not download:
            raise ValueError(f"Missing {filename}. Use --folder or --download.")
        with urlopen(BASE + filename, timeout=60) as r:
            raw = r.read(4000000)
    check(hashlib.sha256(raw).hexdigest() == INPUTS[tag])
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(raw)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def sample(rows, day):
    hours = rows[day * 24 : (day + 28) * 24]
    blocks = [[], []]
    for row in hours:
        y = Fraction(row["Real price"])
        ref = abs(Fraction(row["LEAR Ensemble"]) - y)
        columns = [Fraction(row[name]) - y for name in METHODS]
        blocks[int(row[""][11:13]) // 12].append((columns, ref))
    check(all(len(b) == 336 for b in blocks))
    return blocks, [hours[0][""][:10], hours[-1][""][:10]]


def dot(values, w):
    return sum(x * v for x, v in zip(values, w, strict=True) if v)


def evaluate_bound(blocks, n, recipe):
    # A witness chooses a direction in [-1,1] for every observation. Any
    # direction works if the final inequalities hold. Recreate the direction
    # from the original decimals, then check the inequalities exactly.
    ids = recipe["from"]
    check(ids and len(ids) == len(set(ids)) and min(ids) >= 0 and max(ids) < n)
    proj = [Fraction(0)] * n
    total = 0
    for half, raw, mass in recipe["terms"]:
        weights = list(map(int, raw))
        multiplier = int(mass)
        check(multiplier > 0 and half in (0, 1) and min(weights) >= 0 and sum(weights) > 0)
        total += multiplier * len(blocks[half])
        for cols, ref in blocks[half]:
            residual = dot([cols[i] for i in ids], weights)
            direction = (residual > 0) - (residual < 0)
            for i in range(n):
                proj[i] += multiplier * (direction * cols[i] - ref)
    check(total > 0)
    return [p / total for p in proj]


def measured(blocks, weights):
    mass = sum(weights)
    check(mass > 0 and all(type(w) is int and w >= 0 for w in weights))
    return [
        sum(abs(dot(cols[: len(weights)], weights)) for cols, _ in b) / (len(b) * mass)
        for b in blocks
    ]


def reference(blocks):
    return [sum(v for _, v in b) / len(b) for b in blocks]


def rounded(value):
    return round(float(value), 9)


def test(blocks, w):
    target = reference(blocks)
    actual = measured(blocks, w)
    every = measured(blocks, [1] * 8)
    return {
        "target": list(map(rounded, target)),
        "measured": list(map(rounded, actual)),
        "passed": all(x <= y for x, y in zip(actual, target, strict=True)),
        "eight": list(map(rounded, every)),
        "eight_passed": all(x <= y for x, y in zip(every, target, strict=True)),
    }


def evaluate(folder, examples, download=False):
    check([(p["market"], p["day"], len(p["weights"])) for p in examples] == EXPECTED)
    archives = {name: load(folder, name, download) for name in INPUTS}
    results = []
    for case in examples:
        day = case["day"]
        weight = case["weights"]
        n = len(weight)
        rows = archives[case["market"]]
        current, dates = sample(rows, day)
        later, following = sample(rows, day + 28)
        prior = evaluate_bound(current, n, case["earlier"])
        check(min(prior[:-1]) > 0 and prior[-1] < 0)
        tests = [evaluate_bound(current, n, p) for p in case["cuts"]]
        triples = []
        for ids in combinations(range(n), 3):
            floor = max(min(p[i] for i in ids) for p in tests)
            check(floor > 0)
            triples.append({"methods": ids, "lower_bound": rounded(floor)})
        old = test(current, weight)
        check(old["passed"] and sum(x > 0 for x in weight) == 4)
        next_block = test(later, weight)
        scores = [
            list(map(rounded, measured(current, [int(i == j) for j in range(n)])))
            for i in range(n)
        ]
        results.append(
            {
                "market": case["market"],
                "days": dates,
                "methods": METHODS[:n],
                "weights": weight,
                "singles": scores,
                "triples": triples,
                "prior_gap": rounded(min(prior[:-1])),
                "at_least": rounded(min(prior[:-1]) / (min(prior[:-1]) - prior[-1])),
                "original": old,
                "following": following,
                "later": next_block,
            }
        )
    return json.loads(json.dumps(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=DATA)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    cases = json.loads((ROOT / "results/four-proof.json").read_text())
    verified = evaluate(args.folder, cases, args.download)
    check(verified == json.loads((ROOT / "secondwind/data/four.json").read_text()))
    for row in verified:
        print(
            row["market"],
            row["days"][0],
            "minimum 4. Earlier library blocked.",
            len(row["triples"]),
            "triples blocked. Later pass",
            row["later"]["passed"],
        )
