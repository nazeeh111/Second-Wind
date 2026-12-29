"""Fit and freeze two small, fully inspectable multi-output tree ensembles."""
import argparse
import hashlib
import json
import random
import sys
import zlib
from pathlib import Path
from statistics import fmean

from secondwind.codec import PAIRS, measured
from secondwind.retry import (trace, predict, WEIGHTS, FEATURES, SIGNAL, additive)
from .prepare import packets, ROOT

BUDGETS = [64, 96, 128, 160]
N = len(PAIRS)


def supervised_rows():
    for i, (site, col, index, words) in enumerate(packets("train")):
        sizes, x = trace(words)
        y = [measured(words, p) for p in PAIRS]
        if not i % 512:
            print("Measured training packets", i, flush=True)
        yield sizes, x, y


def tree(x, y, rng, rows, depth):
    # At a split, maximize the reduction in squared error, summed over all pairs.
    # Random candidate thresholds keep the fitter small and deterministic.
    n = len(rows)
    totals = [sum(col) for col in zip(*(y[r] for r in rows))]
    if depth == 0 or n < 16:
        return [round(t/n, 6) for t in totals]
    best = 0
    choice = None
    for feature in rng.sample(range(len(x[0])), min(14, len(x[0]))):
        a, b = rng.sample(rows, 2)
        cut = (x[a][feature] + x[b][feature])/2
        left = [i for i in rows if x[i][feature] <= cut]
        nl = len(left)
        nr = n - nl
        if min(nl, nr) < 6:
            continue
        ls = [sum(col) for col in zip(*(y[i] for i in left))]
        gain = sum((n*v-nl*t)**2 for v, t in zip(ls, totals))/(nl*nr*n)
        if gain > best:
            best = gain
            choice = feature, cut, left
    if choice is None:
        return [round(t/n, 6) for t in totals]
    f, cut, left = choice
    right = [i for i in rows if x[i][f] > cut]
    return [f, cut, tree(x, y, rng, left, depth-1), tree(x, y, rng, right, depth-1)]


def fixed(rows, budget):
    stranded = [r[2] for r in rows if min(r[0]) > budget]
    return min(range(N), key=lambda j: (sum(y[j] > budget for y in stranded),
                                        sum(y[j] for y in stranded), j))


def fit(rows, kind, count=20):
    rng = random.Random(1109)
    features = FEATURES if kind == "interaction" else SIGNAL
    x = [values[:len(features)] for sizes, values, y in rows]
    targets = [[v-b for v,b in zip(y, additive(sizes))] if kind == "interaction" else y
               for sizes, values, y in rows]
    trees = [tree(x, targets, rng, rng.sample(range(len(rows)), int(len(rows)*0.85)), 11)
             for _ in range(count)]
    return dict(kind=kind, features=features, pairs=PAIRS, trees=trees, seed=1109,
                training_cases=len(rows), source=json.loads((ROOT/"packets.json").read_text())["digests"]["train"],
                fixed={str(b):fixed(rows,b) for b in BUDGETS}, zlib=zlib.ZLIB_RUNTIME_VERSION)


def run():
    rows = list(supervised_rows())
    for kind in ("signal", "interaction"):
        model = fit(rows, kind)
        data = (json.dumps(model, separators=(",", ":")) + chr(10)).encode()
        out = WEIGHTS/(kind+".json")
        out.write_bytes(data)
        print(kind, len(data), hashlib.sha256(data).hexdigest(), model["fixed"], flush=True)


if __name__ == "__main__":
    run()
