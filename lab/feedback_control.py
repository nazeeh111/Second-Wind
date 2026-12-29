"""Exploratory check after unsealing. Give the three-feature rule the same earlier cases."""

from math import ceil
from statistics import fmean, pstdev

from secondwind.triage import FEATURES

from .forward import REFITS, dataset, read_csv
from .forward_audit import targets, verify_feedback, verify_measurements
from .years import OUT, write_json, write_rows

SHORT = [FEATURES.index(k) for k in ("old_minimum", "gaps", "divisor")]


def score(source, known, later):
    """Use the frozen nine-neighbor definition, including archive-order ties."""
    vectors = [[r.x[i] for i in SHORT] for r in source]
    scales = [pstdev(col) or 1 for col in zip(*vectors)]
    centers = [fmean(col) for col in zip(*vectors)]

    def standard(row):
        return [
            (row.x[i] - c) / s for i, c, s in zip(SHORT, centers, scales, strict=True)
        ]

    data = [(*standard(r), int(targets(known[r.key])[1])) for r in source]
    output = {}
    for r in later:
        a, b, c = standard(r)
        distances = [
            (sum(((a - x) ** 2, (b - y) ** 2, (c - z) ** 2)), label)
            for x, y, z, label in data
        ]
        distances.sort(key=lambda row: row[0])
        output[r.key] = fmean(y for _, y in distances[:9])
    return output


def compare(scores, truth, slots):
    if not (1 <= slots <= len(scores)) or set(scores) != set(truth):
        raise ValueError("Mismatched cases or review budget.")
    order = sorted(scores, key=lambda k: (-scores[k], k))
    cut = scores[order[slots - 1]]
    strict = [k for k in order if scores[k] > cut]
    tied = [k for k in order if scores[k] == cut]
    needed = slots - len(strict)

    def count(keys):
        return sum(truth[k][1] for k in keys)

    hits = count(strict)
    n = count(tied)
    return dict(
        slots=slots,
        first_repairs=sum(truth[k][0] for k in order[:slots]),
        joint_only=count(order[:slots]),
        tie_group=len(tied),
        tie_slots=needed,
        minimum=hits + max(0, needed - (len(tied) - n)),
        maximum=hits + min(needed, n),
        mean_with_random_ties=round(hits + needed * n / len(tied), 5),
    )


def build():
    verify_feedback()
    verify_measurements()
    source, old, _ = dataset("source")
    review, labels, _ = dataset("feedback")
    later, empty, _ = dataset("later")
    if empty:
        raise ValueError("Evaluation inputs have outcomes.")
    inputs = read_csv(OUT / "feedback.csv")
    frozen = read_csv(OUT / "scores.csv")
    picks = {"initial": set()}
    for method in REFITS:
        picks[method] = {r["signature"] for r in inputs if int(r["selected_" + method])}
    # A standalone baseline can also choose its own experiments.
    previous = score(source, old, review)
    picks["neighbor_selected"] = set(
        sorted(previous, key=lambda k: (-previous[k], k))[: ceil(len(review) / 10)]
    )
    votes = [dict(signature=r.key) for r in later]
    outputs = {}
    for method, subset in picks.items():
        extra = [r for r in review if r.key in subset]
        scores = score(source + extra, old | {k: labels[k] for k in subset}, later)
        for row in votes:
            row[method] = scores[row["signature"]]
        if method == "initial" and any(
            scores[r["signature"]] != float(r["three_features"]) for r in frozen
        ):
            raise ValueError(
                "Initial neighbor method does not match the frozen scores."
            )
        outputs[method] = scores
        print("Scored", method, flush=True)
    write_rows(OUT / "neighbor-scores.csv", votes)
    observed = {r["signature"]: targets(r)[:2] for r in read_csv(OUT / "measured.csv")}
    report = dict(
        status="Exploratory controls specified after seeing the primary outcome.",
        neighbor_selection=sorted(picks["neighbor_selected"]),
        methods={},
    )
    for method, subset in picks.items():
        t = dict(
            feedback_cases=len(subset),
            feedback_joint_only=sum(targets(labels[k])[1] for k in subset),
            budgets={},
        )
        for pct in [5, 10, 20, 50]:
            k = ceil(pct * len(later) / 100)
            table = {"neighbors": compare(outputs[method], observed, k)}
            if method != "neighbor_selected":
                key = "interaction" if method == "initial" else method
                table["forest"] = compare(
                    {r["signature"]: float(r[key]) for r in frozen}, observed, k
                )
            t["budgets"][str(pct)] = table
        report["methods"][method] = t
        print(method, t["budgets"]["10"], flush=True)
    write_json(OUT / "neighbor-control.json", report)


if __name__ == "__main__":
    build()
