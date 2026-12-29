"""Reader data for the chronological experiment. No private notebook data is loaded."""

import json

from secondwind.triage import MISSING

from .forward import ACTIVE, dataset, read_csv
from .forward_audit import verify_feedback, verify_measurements
from .years import OUT, ROOT


def build():
    verify_feedback()
    verify_measurements()
    later, _, _ = dataset("later")
    forecasts = read_csv(OUT / "scores.csv")
    outcomes = read_csv(OUT / "measured.csv")
    repairs = read_csv(OUT / "repair-scores.csv")
    controls = json.loads((OUT / "neighbor-control.json").read_text())["methods"]
    display = (*ACTIVE, "all_feedback")
    rows = []
    for case, scores, result, update in zip(
        later, forecasts, outcomes, repairs, strict=True
    ):
        if update["signature"] != case.key or update["initial"] != scores["repair"]:
            raise ValueError("Inconsistent comparison record.")
        a, b, both, first = [
            int(result[k]) for k in ("position", "scale", "joint", "always")
        ]
        vals = case.ref
        rows.append(
            dict(
                id=f"{vals['site']} · {vals['channel']} · {vals['packet']}",
                site=vals["site"],
                channel=vals["channel"],
                signature=case.key,
                old=case.old,
                gaps=case.words.count(MISSING),
                position=a,
                scale=b,
                combined=both,
                first=first,
                actual_repair=int(first <= 96),
                actual_joint=int(min(a, b) > 96 >= both),
                repair=float(scores["repair"]),
                interaction=float(scores["interaction"]),
                updates={
                    name: dict(
                        interaction=float(scores[name]), repair=float(update[name])
                    )
                    for name in display
                },
            )
        )
    raw = json.loads((OUT / "outcomes.json").read_text())
    learning = json.loads((OUT / "learning.json").read_text())
    summary = dict(
        rows=rows,
        budgets=raw["by_budget"],
        results=raw["checks"],
        controls={
            name: {
                k: v["neighbors"]["joint_only"]
                for k, v in controls[name]["budgets"].items()
            }
            for name in ("by_interaction", "neighbor_selected")
        },
        training=learning["earlier"]["eligible"],
        slots=learning["slots"],
        feedback={
            k: {a: b for a, b in v.items() if a != "sha256"}
            for k, v in learning["updates"].items()
        },
    )
    path = ROOT.parent / "secondwind" / "data" / "chronology.json"
    path.write_text(
        json.dumps(summary, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    build()
