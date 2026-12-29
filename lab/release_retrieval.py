"""Regression check of the shipped direct-search isolation on the same, already seen pool."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

from secondwind.discovery import Finder
from secondwind.planner import Index

from .experience import ROOT, build, select


def run(folder):
    history, votes, _, problems, labels, pool, shared = build(folder)
    base = Finder(Index(history)).learn([])
    adjusted = Finder(Index(history + votes)).learn([])
    output = {
        "purpose": "Regression on a previously evaluated corpus. No unseen performance claim."
    }
    for label, allowed in [("full", pool), ("unseen_only", pool - shared)]:
        for ranker in (base, adjusted):
            ranker.index.evidence = [r for r in ranker.index.evidence if r["id"] in allowed]
        scores = []
        counts = Counter()
        for i, q in enumerate(problems):
            target = labels[q["id"]] & allowed
            if not target:
                continue
            original = [r["id"] for r in base.find(q, 11)["leads"]]
            released = select(adjusted, q)
            if original != released["ordered"] or original[:5] != released["active"]:
                raise AssertionError("Other projects' reviews changed direct search")
            learned = released["learned"]
            extra = learned + released["roles"]
            n = len(extra)
            if len(original) < 5 + n:
                raise AssertionError("Could not match review budgets")
            counts.update(
                queries=1,
                direct_unaffected=1,
                learned_suggestions=len(learned),
                learned_hits=len(set(learned) & target),
                next_hits=len(set(original[5 : 5 + len(learned)]) & target),
                extra_suggestions=n,
                extra_hits=len(set(extra) & target),
                same_budget_hits=len(set(original[5 : 5 + n]) & target),
                no_shared_terms=len(released["remote"]),
                hits_no_shared_terms=len(set(released["remote"]) & target),
            )
            scores.append(len(set(original[:5]) & target) / len(target))
            if not i % 40:
                print(label, i, flush=True)
        output[label] = {**counts, "mean_direct_recall": round(fmean(scores), 6)}
        print(label, output[label], flush=True)
    (ROOT / "results" / "release-retrieval.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=ROOT / ".work")
    run(cli.parse_args().folder)
