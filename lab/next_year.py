"""Evaluate the later year only after checking the frozen choices and input digests."""

import json
from math import ceil
from statistics import fmean

from .followup import score
from .forward import METHODS, RANDOM, dataset, ranked, read_csv
from .years import OUT, ROOT, SIZES, digest, write_json, write_rows


def verify():
    manifest = json.loads((OUT / "frozen.json").read_text())
    for path, h in manifest["inputs"].items():
        p = ROOT.parent / path
        if not p.resolve().is_relative_to(ROOT.parent) or digest(p) != h:
            raise ValueError("The fixed score inputs have changed.")
    rows = read_csv(OUT / "scores.csv")
    k = ceil(len(rows) * 0.1)
    if tuple(manifest["methods"]) != METHODS:
        raise ValueError("The declared methods changed.")
    for method in METHODS:
        first = [r["signature"] for r in ranked(rows, method)[:k]]
        if first != manifest["selections"][method]:
            raise ValueError("Selection changed before evaluation.")
    return rows


def observe():
    rankings = verify()
    cases, labels, counts = dataset("later")
    if labels or len(rankings) != len(cases):
        raise ValueError("Prediction and measurement cohorts disagree.")
    outcomes = []
    for i, (c, saved) in enumerate(zip(cases, rankings, strict=True)):
        if c.key != saved["signature"] or c.old != int(saved["old"]):
            raise ValueError("Ranking points to a different input.")
        if not i % 50:
            print("Later comparisons", i, "of", len(cases), flush=True)
        answer = score(c.words)
        if not answer or answer["old"] != c.old:
            raise ValueError("The historical negative outcome did not replicate.")
        outcomes.append({**c.ref, **{k: answer[k] for k in SIZES}})
    return outcomes


def compare(rows, truth, percent):
    k = ceil(len(rows) * percent / 100)
    if k == 0:
        return dict(eligible=0, slots=0)

    def hits(records):
        d = [truth[r["signature"]] for r in records]
        repair = sum(r["always"] <= 96 for r in d)
        joint = sum(min(r["position"], r["scale"]) > 96 >= r["joint"] for r in d)
        return dict(repair=repair, interaction=joint)

    totals = hits(rows)
    values = {}
    selections = {}
    for method in METHODS:
        selected = ranked(rows, method)[:k]
        values[method] = hits(selected)
        selections[method] = {r["signature"] for r in selected}
    distr = {}
    for name in totals:
        random_counts = [values[m][name] for m in RANDOM]
        distr[name] = dict(
            mean=fmean(random_counts), low=min(random_counts), high=max(random_counts)
        )
    return dict(
        eligible=len(rows),
        slots=k,
        possibilities=totals,
        policies=values,
        uniform_expected={q: round(k * v / len(rows), 5) for q, v in totals.items()},
        uniform_updates=distr,
        overlap=len(selections["repair"] & selections["interaction"]),
    )


def aggregate(rows, outcomes):
    truth = {r["signature"]: r for r in outcomes}
    if len(truth) != len(outcomes) or set(truth) != {r["signature"] for r in rows}:
        raise ValueError("Incomplete final observations.")
    budgets = {str(p): compare(rows, truth, p) for p in (5, 10, 20, 50)}
    main = budgets["10"]
    h = {k: v["interaction"] for k, v in main["policies"].items()}
    previous = max(
        h[k]
        for k in (
            "repair",
            "neighbors",
            "three_features",
            "smallest_miss",
            "divisor",
            "frozen_margin",
        )
    )
    previous = max(previous, main["uniform_expected"]["interaction"])
    alternatives = max(h[k] for k in ("interaction", "by_repair", "by_interaction", "uncertain"))
    alternatives = max(alternatives, main["uniform_updates"]["interaction"]["mean"])
    return dict(
        freeze_sha256=digest(OUT / "frozen.json"),
        by_budget=budgets,
        sites={
            s: compare([r for r in rows if r["site"] == s], truth, 10)
            for s in sorted({r["site"] for r in rows})
        },
        checks=dict(
            interaction_over_repair=h["interaction"] > h["repair"],
            interaction_over_fixed_and_neighbors=h["interaction"] > previous,
            conditional_over_declared_comparators=h["conditional"] > alternatives,
        ),
    )


def run():
    outcomes = observe()
    rows = verify()
    write_rows(OUT / "measured.csv", outcomes)
    report = aggregate(rows, outcomes)
    write_json(OUT / "outcomes.json", report)
    print("Primary", report["by_budget"]["10"], flush=True)
    print(report["checks"])


if __name__ == "__main__":
    run()
