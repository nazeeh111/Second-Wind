"""Test the cost of learning from an earlier set of paper endorsements.

Reads only the evaluation inputs already obtained via lab.retrieval. No upstream
strings, embeddings, identifiers or derived model weights are included in the result.
"""

from collections import Counter
import json
from pathlib import Path
from statistics import fmean
import argparse

from .retrieval import ROOT, corpus, clean
from secondwind.planner import Index, active_at
from secondwind.discovery import Finder


def record(cls, key, **fields):
    return dict(type=cls, id=key, date="2000-01-01", **fields)


def build(folder):
    reference = json.loads((ROOT / "results" / "retrieval.json").read_text())
    (q, p, y, dev), (t, r, good, test) = (
        corpus(folder / ("mir." + part)) for part in ("dev", "test")
    )
    if dev["digest"] != reference["dev"]["digest"] or test["digest"] != reference["test"]["digest"]:
        raise ValueError("MIR input differs from the first retrieval study.")
    if set(q) & set(t) or any(p[k] != r[k] for k in set(p) & set(r)):
        raise ValueError("ID overlap differs from the reviewed setup")
    seen = set(map(clean, q.values()))
    prefix = lambda k: "q" + k
    key = lambda k: "e" + k
    past = [
        record("idea", prefix(k), title="", observation=s, field="Problem") for k, s in q.items()
    ]
    problems = [
        record("idea", prefix(k), title="", observation=t[k], field="Problem")
        for k in sorted(t)
        if good[k] and clean(t[k]) not in seen
    ]
    history = past + problems
    history.extend(
        record("evidence", key(k), title="", text=s, grade="lead", field="Paper", source="")
        for k, s in (p | r).items()
    )
    edges = [(prefix(k), key(c)) for k in sorted(y) for c in sorted(y[k])]
    votes = [
        record("review", "v" + str(i), idea=a, target=b, useful=True)
        for i, (a, b) in enumerate(edges)
    ]
    undo = [record("withdraw", "u" + str(i), target=v["id"]) for i, v in enumerate(votes)]
    labels = {prefix(k): {key(c) for c in targets} for k, targets in good.items()}
    return (
        history,
        votes,
        undo,
        problems,
        labels,
        set(map(key, r)),
        set(map(key, p)) & set(map(key, r)),
    )


def select(finder, problem):
    view = finder.find(problem, 5)
    next_direct = finder.find(problem, 11)["leads"]
    return dict(
        ordered=[r["id"] for r in next_direct],
        active=[r["id"] for r in view["leads"]],
        learned=[r["id"] for r in view["experience"]],
        roles=[r["id"] for r in view["analogies"]],
        remote=[
            r["id"] for lane in ("experience", "analogies") for r in view[lane] if not r["terms"]
        ],
    )


def run(folder):
    history, votes, undo, problems, labels, pool, shared = build(folder)

    def create(records):
        f = Finder(Index(active_at(records, "2000-01-01")), share_feedback=True)
        return f.learn([])

    plain = create(history)
    trained = create(history + votes)
    removed = create(history + votes + undo)
    if trained.examples and (plain.examples or removed.examples):
        raise AssertionError("Old feedback still present")
    if len(trained.examples) != 108:
        raise AssertionError("Review history changed")
    output = dict(reviews=len(votes), repeated_papers=len(shared))
    # Both pools preserve the teacher vectors. Only what can be recommended differs.
    for part, candidates in (("full", pool), ("unseen_only", pool - shared)):
        for f in (plain, trained, removed):
            f.index.evidence = [e for e in f.index.evidence if e["id"] in candidates]
        counts = Counter()
        recalls = {
            k: []
            for k in ("direct", "with_votes", "learned", "next_direct", "all_extras", "same_budget")
        }
        for i, problem in enumerate(problems):
            truth = labels[problem["id"]] & candidates
            if not truth:
                continue
            if not i % 40:
                print(part, i, flush=True)
            initial = select(plain, problem)
            update = select(trained, problem)
            if initial != select(removed, problem):
                raise AssertionError(
                    "Corrections did not restore the original return set and order"
                )
            before = initial["active"]
            after = update["active"]
            a = set(before) & truth
            b = set(after) & truth
            counts.update(
                queries=1,
                positives=len(truth),
                changed=before != after,
                helped=len(b) > len(a),
                hurt=len(b) < len(a),
                gained=len(b - a),
                lost=len(a - b),
            )
            if after != update["ordered"][:5]:
                raise AssertionError("Different immediate and extended direct order")
            lists = {"direct": before, "with_votes": after}
            for name, baseline, add in (
                ("learned", "next_direct", update["learned"]),
                ("all_extras", "same_budget", update["learned"] + update["roles"]),
            ):
                extra = update["ordered"][len(after) : len(after) + len(add)]
                if len(extra) != len(add):
                    raise AssertionError("Unmatched review counts")
                counts.update(
                    {
                        name + "_queries": int(bool(add)),
                        name + "_slots": len(add),
                        name + "_hits": len(set(add) & truth),
                        baseline + "_hits": len(set(extra) & truth),
                    }
                )
                lists[name] = after + add
                lists[baseline] = after + extra
            counts.update(
                no_shared_terms=len(update["remote"]),
                hits_no_shared_terms=len(set(update["remote"]) & truth),
            )
            for key, ids in lists.items():
                recalls[key].append(len(set(ids) & truth) / len(truth))
        output[part] = dict(
            candidates=len(candidates),
            **counts,
            withdrawal_restored=counts["queries"],
            recall={k: round(fmean(v), 6) for k, v in recalls.items()},
        )
        print(part, output[part], flush=True)
    (ROOT / "results" / "experience.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=ROOT / ".work")
    run(cli.parse_args().folder)
