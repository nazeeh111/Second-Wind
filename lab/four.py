"""Reduce the three forward four-member findings to portable proof recipes.

The checker needs only two public CSVs. They are never copied to a release.
"""

import json
from itertools import combinations
from pathlib import Path

from secondwind.library import challenge_from
from secondwind.minimum import signed_test

from .library_study import select
from .partner_study import CACHE, DATA, FILES, ROOT, panel, save, series, source
from .verify_four import evaluate

# Small integer versions found by rounding multiples of the stronger witness.
RECIPES = {
    ("FR", 308): [3, 1, 3, 0, 2],
    ("FR", 504): [2, 1, 1, 0, 1],
    ("PJM", 252): [2, 1, 5, 0, 0, 9],
}


def compact(terms, ids):
    return {
        "from": list(ids),
        "terms": [[k, list(map(str, mix)), str(value)] for k, mix, value in terms],
    }


def compress(groups, proof, weights):
    ids = range(len(weights))
    before = proof["before"]
    if before != "blocked":
        raise ValueError("Expected an earlier contradiction.")
    old = proof["support"]
    original = select(groups, ids[:-1])
    if min(challenge_from(original, old).scores(original)) <= 0:
        raise ValueError("Invalid prior.")
    candidates = []
    for members, terms in proof["relaxed"]["blocked"]:
        challenge, values = signed_test(groups, members, terms)
        candidates.append((compact(terms, members), values, challenge.divisor))
    chosen = []
    for sub in combinations(ids, 3):
        # Keep the strongest available separation of each triple.
        item, values, _ = max(candidates, key=lambda x: min(x[1][i] for i in sub) / x[2])
        if min(values[i] for i in sub) <= 0:
            raise ValueError("A three-member alternative is still open.")
        if item not in chosen:
            chosen.append(item)
    return {"weights": weights, "earlier": compact(old, ids[:-1]), "cuts": chosen}


def run(folder):
    transcripts = json.loads((CACHE / "minima.json").read_text())
    examples = []
    for item in transcripts:
        for change in item["changes"]:
            if change["order"] != "forward" or change["minimum"] != 4:
                continue
            name = change["market"]
            day = change["day"]
            weights = RECIPES[name, day]
            margin = max(change["stable"])
            rows = series(source(next(f for f in FILES["files"] if f["id"] == name), folder))
            groups = select(panel(rows[day * 24 : (day + 28) * 24]), range(len(weights)))
            result = compress(groups, change["shifts"][str(margin)], weights)
            examples.append({"market": name, "day": day, **result})
    summary = evaluate(folder, examples)
    print("Proof", save(ROOT / "results/four-proof.json", examples))
    print("Display", save(ROOT / "secondwind/data/four.json", summary))


if __name__ == "__main__":
    from argparse import ArgumentParser

    arguments = ArgumentParser(description=__doc__)
    arguments.add_argument("--folder", type=Path, default=DATA)
    run(arguments.parse_args().folder)
