"""Use rejected experiments to predict what they will do together."""
from functools import lru_cache
from pathlib import Path
from statistics import fmean
from math import log2
import json

from .codec import (TRANSFORMS, PAIRS, SINGLES, label, measured, residuals,
                    validate_packet)

WEIGHTS = Path(__file__).parent / "data" / "models"
SUMMARY = ("distinct", "zeros", "abs.mean", "nonzero.width", "bits.mean", "ones",
           "p50", "p90", "p99", "peak", "signed.mean", "changes")
SIGNAL = [f"raw.{name}" for name in SUMMARY] + ["movement", "day_movement", "linear_movement"]
FEATURES = (SIGNAL + [f"{t}.{key}" for t in TRANSFORMS[1:] for key in SUMMARY]
            + [f"size.{c}" for _, c in SINGLES[len(TRANSFORMS):]])


def describe(seq):
    values = sorted(abs(x) for x in seq)
    return [len(set(seq)), seq.count(0), fmean(values),
            max(values).bit_length(), fmean(a.bit_length() for a in values),
            sum((x & 65535).bit_count() for x in seq), values[64], values[115], values[126],
            values[-1], fmean(seq), sum(x != y for x, y in zip(seq, seq[1:]))]


def trace(words):
    """Measure ONLY individual attempts, including what each failed transform left."""
    words = validate_packet(words)
    sizes = [measured(words, key) for key in SINGLES]
    derived = [residuals(words, p) for p in TRANSFORMS[1:]]
    x = describe(words)
    x.extend(fmean(abs(a) for a in derived[i][n:]) for i, n in ((0,1), (2,24), (1,2)))
    for v in derived:
        x.extend(describe(v))
    x.extend(sizes[len(TRANSFORMS):])
    return sizes, x


def additive(sizes):
    baseline = dict(zip(SINGLES, sizes, strict=True))
    return [baseline[(p, "words")] + baseline[("raw", c)] - sizes[0] for p, c in PAIRS]


def correction(tree, x):
    while len(tree) == 4:
        feature, cut, left, right = tree
        tree = left if x[feature] <= cut else right
    return tree


def predict(model, sizes, x):
    if model["kind"] == "interaction":
        offset = additive(sizes)
    else:
        offset = [0] * len(PAIRS)
    leaves = [correction(tree, x) for tree in model["trees"]]
    return [round(o + fmean(pred), 4) for o, pred in zip(offset, zip(*leaves), strict=True)]


@lru_cache
def load(kind="interaction"):
    if kind not in ("interaction", "signal"):
        raise ValueError(kind)
    model = json.loads((WEIGHTS / (kind + ".json")).read_text())
    if (model["kind"] != kind or model["pairs"] != list(map(list, PAIRS)) or
            model["features"] != (FEATURES if kind == "interaction" else SIGNAL)):
        raise ValueError("Incompatible retry model")
    return model


def trial(seq, budget=96, *, all_pairs=False):
    words = validate_packet(seq)
    if type(budget) is not int or not 1 <= budget <= 65535:
        raise ValueError("Supply a positive byte budget up to 65,535.")
    sizes, x = trace(words)
    prediction = predict(load(), sizes, x)
    order = sorted(range(len(PAIRS)), key=prediction.__getitem__)
    first = order[0]
    key = PAIRS[first]
    actual = measured(words, key)
    singles = dict(zip(SINGLES, sizes))
    p, c = key
    stranded = min(sizes) > budget
    result = dict(budget=budget, stranded=stranded, fits=actual <= budget,
                  rescue=stranded and actual <= budget, pair=list(key), method=label(key),
                  predicted=round(prediction[first], 1), bytes=actual, margin=budget-actual,
                  roundtrip=True, best_single=min(sizes), interaction=additive(sizes)[first]-actual,
                  attempts=[{"name": label(k), "bytes": n, "component": k in ((p, "words"), ("raw", c))}
                            for k, n in singles.items()],
                  alternatives=[{"name":label(PAIRS[i]), "predicted":round(prediction[i], 1)}
                                for i in order[1:4]])
    if all_pairs:
        result["grid"] = [{"name": label(PAIRS[i]), "bytes": measured(words, PAIRS[i]),
                           "predicted": round(prediction[i], 1)} for i in order]
    return result
