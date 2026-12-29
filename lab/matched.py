"""Post-result check on both predictions from the same frozen forest after feedback."""

import json
from math import ceil

from .feedback_control import compare
from .forward import MODELS, REFITS, dataset, predict, read_csv
from .forward_audit import targets, verify_feedback, verify_measurements
from .years import OUT, write_json, write_rows


def build():
    verify_feedback()
    verify_measurements()
    previous = read_csv(OUT / "scores.csv")
    candidates, empty, _ = dataset("later")
    if empty:
        raise ValueError("Expected unlabelled inputs.")
    rows = [dict(signature=c.key) for c in candidates]
    for name in ("initial", *REFITS):
        weights = json.loads((MODELS / (name + ".json")).read_text())
        for candidate, earlier, record in zip(candidates, previous, rows, strict=True):
            guess = predict(weights, candidate.x)
            key = "interaction" if name == "initial" else name
            if (
                earlier["signature"] != candidate.key
                or float(earlier[key]) != guess["interaction"]
            ):
                raise ValueError("Frozen interaction score changed.")
            if name == "initial" and guess["repair"] != float(earlier["repair"]):
                raise ValueError("Frozen repair score changed.")
            record[name] = guess["repair"]
    write_rows(OUT / "repair-scores.csv", rows)
    truth = {r["signature"]: targets(r)[:2] for r in read_csv(OUT / "measured.csv")}
    report = dict(
        status="Post-result control. Repair ordering after feedback was not a primary endpoint.",
        methods={},
    )
    for name in ("initial", *REFITS):
        scores = {r["signature"]: r[name] for r in rows}
        summary = {
            str(pct): compare(scores, truth, ceil(pct * len(rows) / 100))
            for pct in (5, 10, 20, 50)
        }
        report["methods"][name] = summary
        print(name, summary["10"])
    write_json(OUT / "repair-control.json", report)


if __name__ == "__main__":
    build()
