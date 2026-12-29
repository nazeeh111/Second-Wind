"""Compact ordered outcome table for the interactive allocation experiment."""

import csv
import json

from secondwind.api import DATA

ROOT = DATA.parents[1]


def build():
    with (ROOT / "results/followup.csv").open(newline="") as src:
        follow = {
            (r["site"], r["channel"], r["index"]): r
            for r in csv.DictReader(src)
            if r["split"] == "confirmation"
        }
    rows = []
    with (ROOT / "results/triage.csv").open(newline="") as source:
        for r in csv.DictReader(source):
            site, channel, i = r["site"], r["channel"], r["packet"]
            m = follow[site, channel, i]
            rows.append(
                dict(
                    id=site + " · " + channel + " · " + i,
                    site=site,
                    channel=channel,
                    signature=r["signature"],
                    interaction=float(r["interaction"]),
                    repair=float(r["repair"]),
                    actual_repair=int(r["actual_repair"]),
                    actual_joint=int(r["actual_interaction"]),
                    old=int(m["old"]),
                    gaps=int(m["missing"]),
                    position=int(m["position"]),
                    scale=int(m["scale"]),
                    combined=int(m["joint"]),
                    first=int(m["always"]),
                )
            )
    out = {
        "rows": rows,
        "budgets": json.loads((ROOT / "results/triage.json").read_text())["budgets"],
        "stress": json.loads((ROOT / "results/stress.json").read_text())["all"],
    }
    (DATA / "allocation.json").write_text(
        json.dumps(out, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    build()
