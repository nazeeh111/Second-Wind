"""Freeze time-ordered model updates, choices and rankings before any final interventions."""

import argparse
import csv
import json
import random
from dataclasses import dataclass
from hashlib import sha256
from math import ceil
from statistics import fmean, pstdev

from secondwind.transfer import forecast, prepare
from secondwind.triage import FEATURES, NAMES, WEIGHTS, features

from .train import tree
from .triage import labels
from .years import OUT, ROOT, SIZES, digest, population, write_json, write_rows

RANDOM = tuple("uniform_" + str(i) for i in range(100, 108))
ACTIVE = ("by_repair", "by_interaction", "uncertain", "conditional")
REFITS = (*ACTIVE, *RANDOM, "all_feedback")
START = (
    "repair",
    "interaction",
    "neighbors",
    "three_features",
    "smallest_miss",
    "divisor",
    "frozen_margin",
)
METHODS = (*START, *REFITS)
MODELS = OUT / "weights"


@dataclass
class Case:
    ref: dict
    words: tuple
    old: int
    x: list

    @property
    def key(self):
        return self.ref["signature"]


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def dataset(part):
    """Select by old minimum. A later case has no field for new trial outcomes."""
    if part == "feedback":
        previous = {
            (r["site"], r["channel"], int(r["index"])): r
            for r in read_csv(ROOT.parent / "results" / "followup.csv")
            if r["split"] == "confirmation"
        }
    elif part in ("source", "later"):
        file = OUT / ("source.csv" if part == "source" else "eligible.csv")
        previous = {(r["site"], r["channel"], int(r["packet"])): r for r in read_csv(file)}
    else:
        raise ValueError("Unknown period.")
    cases = []
    values = {}
    candidates, counts = population(part)
    for ref, words in candidates:
        r = previous.get((ref["site"], ref["channel"], ref["packet"]))
        if r is None:
            continue
        if "signature" in r and ref["signature"] != r["signature"]:
            raise ValueError("Stale packet index.")
        n = int(r["old"])
        if n <= 96 or ref["signature"] in values:
            raise ValueError("Wrong population.")
        if part != "later":
            values[ref["signature"]] = {k: int(r[k]) for k in SIZES}
        elif set(r) - set(ref) != {"old"}:
            raise ValueError("A later input contains fields outside the old archive.")
        cases.append(Case(ref, words, n, features(words, n)))
    if part in ("source", "later") and len(cases) != len(previous):
        raise ValueError("Missing or extra cases.")
    return cases, values, {**counts, "eligible": len(cases)}


def fit(cases, outcomes):
    x = [r.x for r in cases]
    y = [labels(outcomes[r.key]) for r in cases]
    rng = random.Random(5409)
    forest = [tree(x, y, rng, rng.sample(range(len(x)), int(0.85 * len(x))), 8) for _ in range(32)]
    return dict(
        outcomes=NAMES,
        features=FEATURES,
        seed=5409,
        trees=forest,
        cases=len(cases),
        sums=list(map(sum, zip(*y))),
        supervision_digest=sha256(json.dumps([x, y], separators=(",", ":")).encode()).hexdigest(),
    )


def predict(model, x):
    votes = []
    for root in model["trees"]:
        node = root
        while len(node) == 4:
            i, cut, left, right = node
            node = left if x[i] <= cut else right
        votes.append(node)
    return dict(zip(NAMES, [round(fmean(a), 7) for a in zip(*votes, strict=True)], strict=True))


def feedback_scores(pred):
    p, q = pred["interaction"], pred["joint"]
    if not 0 <= p <= q <= 1:
        raise ValueError("Necessity must imply joint feasibility.")
    return dict(
        by_repair=pred["repair"],
        by_interaction=p,
        uncertain=4 * p * (1 - p),
        conditional=4 * p * (q - p) / q if q else 0,
    )


def choose(model, cases):
    k = ceil(len(cases) * 0.10)
    summ = []
    for c in cases:
        pred = predict(model, c.x)
        summ.append(dict(**c.ref, old=c.old, feasible=pred["joint"], **feedback_scores(pred)))
    choices = {}
    for name in ACTIVE:
        chosen = sorted(summ, key=lambda r: (-r[name], r["signature"]))[:k]
        choices[name] = {r["signature"] for r in chosen}
    for name in RANDOM:
        seed = int(name.split("_")[-1])
        choices[name] = set(random.Random(seed).sample([c.key for c in cases], k))
    choices["all_feedback"] = {c.key for c in cases}
    rows = [
        dict(
            row,
            **{
                "selected_" + key: int(row["signature"] in picked)
                for key, picked in choices.items()
            },
        )
        for row in summ
    ]
    return choices, rows


def train():
    train_cases, values, train_counts = dataset("source")
    review, reviewed, review_counts = dataset("feedback")
    if not values.keys().isdisjoint(reviewed):
        raise ValueError("Same payload in earlier and feedback year.")
    print("Training on source only", train_counts, flush=True)
    base = fit(train_cases, values)
    write_json(MODELS / "initial.json", base, compact=True)
    selections, rows = choose(base, review)
    write_rows(OUT / "feedback.csv", rows)
    summary = dict(
        earlier=train_counts, feedback=review_counts, slots=ceil(len(review) * 0.1), updates={}
    )
    for method in REFITS:
        selected = selections[method]
        subset = [r for r in review if r.key in selected]
        chosen_y = {r.key: reviewed[r.key] for r in subset}
        # No unselected feedback label can reach this fit. Always preserve file order.
        model = fit(train_cases + subset, values | chosen_y)
        path = MODELS / (method + ".json")
        write_json(path, model, compact=True)
        summary["updates"][method] = dict(
            reviewed=len(subset),
            repair=sum(labels(v)[0] for v in chosen_y.values()),
            interaction=sum(labels(v)[1] for v in chosen_y.values()),
            sha256=digest(path),
        )
        print(method, summary["updates"][method], flush=True)
    write_json(OUT / "learning.json", summary)


def baselines(train_cases, values):
    x = [r.x for r in train_cases]
    centers = [fmean(col) for col in zip(*x)]
    scales = [pstdev(col) or 1 for col in zip(*x)]

    def standard(z):
        return [(v - c) / s for v, c, s in zip(z, centers, scales, strict=True)]

    normalized = [(standard(r.x), labels(values[r.key])[1]) for r in train_cases]
    short = [FEATURES.index(k) for k in ("old_minimum", "gaps", "divisor")]

    def scores(row):
        z = standard(row.x)

        def neighbors(which):
            pairs = sorted(
                normalized, key=lambda pair: sum((z[j] - pair[0][j]) ** 2 for j in which)
            )
            return fmean(v for _, v in pairs[:9])

        sizes = []
        for arm in (1, 2, 3):
            side, w = prepare(row.words, arm)
            sizes.append(min(forecast(w)) + len(side) - 1)
        a, b, both = sizes
        return dict(
            neighbors=neighbors(range(len(z))),
            three_features=neighbors(short),
            smallest_miss=-row.old,
            divisor=row.x[FEATURES.index("divisor")],
            frozen_margin=round(min(96 - both, min(a, b) - 96), 5),
        )

    return scores


def ranked(rows, method):
    return sorted(
        rows,
        key=lambda r: (
            -float(r[method]),
            int(r["old"]) if method == "divisor" else 0,
            r["signature"],
        ),
    )


def freeze():
    base, values, _ = dataset("source")
    later, unknown, counts = dataset("later")
    if unknown or not later:
        raise ValueError("Final population has labels or is empty.")
    early = json.loads((OUT / "learning.json").read_text())
    frozen = {
        name: json.loads((MODELS / (name + ".json")).read_text()) for name in ("initial", *REFITS)
    }
    simple = baselines(base, values)
    rows = []
    for n, c in enumerate(later):
        if n % 100 == 0:
            print("Forecasting", n, "of", len(later), flush=True)
        initial = predict(frozen["initial"], c.x)
        forecasts = {name: predict(frozen[name], c.x)["interaction"] for name in REFITS}
        rows.append(
            dict(
                **c.ref,
                old=c.old,
                repair=initial["repair"],
                interaction=initial["interaction"],
                **simple(c),
                **forecasts,
            )
        )
    write_rows(OUT / "scores.csv", rows)
    paths = [
        OUT / name
        for name in (
            "source.csv",
            "source.json",
            "feedback.csv",
            "learning.json",
            "eligible.csv",
            "eligible.json",
            "scores.csv",
        )
    ]
    paths.extend(MODELS / (name + ".json") for name in frozen)
    paths.extend(
        [
            WEIGHTS / "signal.json",
            ROOT / "source.i16",
            ROOT / "confirmation.i16",
            ROOT / "later.i16",
        ]
    )
    commitment = dict(
        inputs={str(f.relative_to(ROOT.parent)): digest(f) for f in paths},
        target=counts,
        feedback_slots=early["slots"],
        methods=METHODS,
        selections={
            k: [r["signature"] for r in ranked(rows, k)[: ceil(0.1 * len(rows))]] for k in METHODS
        },
    )
    write_json(OUT / "frozen.json", commitment)
    print("Frozen", digest(OUT / "frozen.json"), "cohort", counts, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("train", "freeze"))
    if parser.parse_args().step == "train":
        train()
    else:
        freeze()
