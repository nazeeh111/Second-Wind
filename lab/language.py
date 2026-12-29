"""Induce two vocabularies per mechanism. All fitting works offline from term statistics."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from math import log, sqrt
from pathlib import Path
from urllib.request import urlopen

from secondwind.language import WEIGHTS, tokens

ROOT = WEIGHTS.parents[2]
TRAIN = ROOT / "inputs" / "roles.tsv"
STATS = TRAIN.with_name("vocabulary.json")
URL = "https://raw.githubusercontent.com/jiyoung98/arXiv_metadata/bb261cb3f67f04c1c893480842fffbdc6e28bcc5/result.json"
SHA = "518f4d2262d47dd4e8ff348d7373636c7afe8a033e9045c29df586585a5cbe72"
SIDES = ("failure", "remedy")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def seed():
    with TRAIN.open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


def anchors(roles):
    return {r["name"]: {s: Counter(tokens(r[s])) for s in SIDES} for r in roles}


def statistics(raw):
    if digest(raw) != SHA:
        raise ValueError("Archive hash mismatch")
    data = json.loads(raw)
    roles = anchors(seed())
    # Restrict expansion statistics to relevant engineering and learning categories.
    included = re.compile(
        r"Machine Learning|Vision|Robotics|Systems and Control|Audio|Graphics|"
        r"Image and Video|Signal Processing|Artificial Intelligence|Information Retrieval|"
        r"Distributed|Hardware|Multimedia|Instrumentation|Architecture|Computational Physics"
    )
    skip = re.compile(
        r"cryptogr|security|biolog|medical|clinical|malware|offensiv|adversarial", re.I
    )
    grounding = {k: set(v["failure"]) | set(v["remedy"]) for k, v in roles.items()}
    terms = Counter()
    hits = Counter()
    peers = defaultdict(Counter)
    n = 0
    for paper in data.values():
        sub = str(paper["subject"])
        if not included.search(sub) or skip.search(sub + " " + paper["title"]):
            continue
        desc = paper["description"]
        abstract = desc[0] if isinstance(desc, list) else desc
        bag = set(tokens(paper["title"] + " " + abstract))
        n += 1
        terms.update(bag)
        for role, words in grounding.items():
            if len(bag & words) >= 3:
                hits[role] += 1
                peers[role].update(bag)
    return {
        "corpus_url": URL,
        "corpus_digest": SHA,
        "seeds": digest(TRAIN.read_bytes()),
        "scanned": len(data),
        "included": n,
        "labels": hits,
        "df": {t: k for t, k in terms.items() if k >= 2},
        "peers": {r: {t: k for t, k in group.items() if k >= 3} for r, group in peers.items()},
    }


def fit(stats):
    source = seed()
    if digest(TRAIN.read_bytes()) != stats["seeds"]:
        raise ValueError("Seeds changed. Recalculate the vocabulary with --download or --corpus.")
    roots = anchors(source)
    df = Counter(
        t for pair in roots.values() for t in (pair["failure"].keys() | pair["remedy"].keys())
    )
    n = stats["included"]
    idf = {t: round(min(5, 1 + log((1 + n) / (1 + k))), 5) for t, k in stats["df"].items()}
    roles = {}
    for row in source:
        name = row["name"]
        prior = roots[name]
        d = {"test": row["test"], "rival": row["rival"]}
        total = stats["labels"].get(name, 0)
        # Credited terms have a positive prevalence lift in weakly assigned documents.
        extra = {}
        for t, freq in stats["peers"].get(name, {}).items():
            lift = log((freq + 1) * (n + 2) / ((total + 2) * (stats["df"][t] + 1)))
            if lift > 0.85 and t not in df:
                extra[t] = round(min(0.48, 0.11 * lift * log(1 + freq)), 5)
        expansion = dict(sorted(extra.items(), key=lambda x: (-x[1], x[0]))[:36])
        for side in SIDES:
            other = prior["remedy" if side == "failure" else "failure"]
            weights = expansion.copy()
            for t in prior[side].keys() | other.keys():
                strength = sqrt(prior[side][t]) + 0.58 * sqrt(other[t])
                weights[t] = round(strength * min(1.20, idf.get(t, 5) / 4) / sqrt(df[t]), 5)
            d[side] = weights
        roles[name] = d
    return dict(
        roles=roles,
        idf=idf,
        scanned=stats["scanned"],
        included=n,
        seeds=stats["seeds"],
        corpus_digest=stats["corpus_digest"],
    )


def dump(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    grp = cli.add_mutually_exclusive_group()
    grp.add_argument("--download", action="store_true")
    grp.add_argument("--corpus", type=Path)
    a = cli.parse_args()
    if a.download or a.corpus:
        if a.download:
            with urlopen(URL, timeout=60) as src:
                raw = src.read(5_000_000)
        else:
            raw = a.corpus.read_bytes()
        stats = statistics(raw)
        STATS.write_text(dump(stats))
    else:
        stats = json.loads(STATS.read_text())
    weights = fit(stats)
    target = WEIGHTS / "bridges.json"
    target.write_text(dump(weights))
    print(
        "Scanned",
        stats["scanned"],
        "included",
        stats["included"],
        "vocabulary",
        len(weights["idf"]),
    )
    print("Training contexts", stats["labels"])
    print(digest(target.read_bytes()))
