"""Recreate one whole negative → negative → negative → positive trajectory."""

import csv
import json

from secondwind.contrasts import ARMS, HEAD
from secondwind.experiment import packet_events
from secondwind.recheck import capability, observed, pending
from secondwind.transfer import examine

from .prepare import ROOT, packets


def build():
    site, channel, index, words = next(
        p for p in packets("test") if p[:3] == ("Shunyi", "PM2.5", 15)
    )
    day = "2026-12-28"
    name = "Shunyi air sensor"
    result = examine(words, 96)
    if not result["only_joint"] or not result["first_recovery"]:
        raise ValueError("This runtime did not reproduce the recorded rescue.")
    records = packet_events(words, 96, name, when=day)
    root = records[0]
    root.update(
        title="Recover a stranded air sensor packet",
        observation="A 96-byte link could not carry 128 readings. All 30 original attempts missed, including 20 combinations. The smallest used 161 bytes.",
        cause="One missing value turned into a large numerical jump. Every valid value was also a multiple of ten, so the packet kept precision it did not use.",
        rival="Perhaps either change would suffice, or a different original pairing could fit.",
        test="Test all four representations on the same packet, charge for positions and scale, then decode all 128 words. A genuine joint recovery must fail under either change alone.",
        source="UCI Beijing Multi-Site Air Quality · Shunyi PM2.5 · packet 15 · 20–25 May 2016 · 10.24432/C5RK5G",
    )
    stages = [{"title": "Original search", "id": records[-1]["id"]}]
    for key in ("positions", "scale"):
        records.append(capability(key, day))
        due = list(pending(records, day))
        for item, arm, methods in due:
            additions = observed(item, arm, methods, day)
            records.extend(additions)
            stages.append(
                {
                    "title": ["Original search", "Positions only", "Scale only", "Both changes"][
                        arm
                    ],
                    "id": additions[-1]["id"],
                }
            )
    if len(stages) != 4:
        raise ValueError("Missing example stages")
    for row, arm in zip(stages, result["arms"]):
        e = next(r for r in records if r["id"] == row["id"])
        row["chosen"] = e["observed"][0]["value"]
        row["best"] = arm["bytes"]
    data = dict(
        id=root["id"],
        site=site,
        channel=channel,
        index=index,
        words=words,
        trial=result,
        steps=stages,
    )
    return records, data


def write():
    rows, data = build()
    (ROOT.parent / "secondwind" / "data" / "recovery.json").write_text(
        json.dumps(data, indent=2) + "\n"
    )
    (ROOT.parent / "examples" / "shunyi.json").write_text(json.dumps(data["words"]) + "\n")
    (ROOT.parent / "examples" / "stopped.json").write_text(
        json.dumps(rows[:6], indent=2, ensure_ascii=False) + "\n"
    )
    for method in ("positions", "scale"):
        (ROOT.parent / "examples" / (method + ".json")).write_text(
            json.dumps(capability(method, "2026-12-28"), indent=2) + "\n"
        )
    with (ROOT.parent / "examples" / "shunyi.trials.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEAD)
        w.writeheader()
        for arm, step in zip(ARMS, data["steps"]):
            w.writerow(
                dict(
                    id="shunyi15-" + arm,
                    date="2026-12-28",
                    study="air-sensor",
                    case="shunyi-pm25-15",
                    protocol="best of 20 pairs with all headers",
                    field="Telemetry",
                    method_a="Separate missing positions",
                    method_b="Preserve the exact scale",
                    metric="packet_size",
                    unit="B",
                    op="<=",
                    target=96,
                    arm=arm,
                    value=step["best"],
                    source=step["id"],
                )
            )
    return rows


if __name__ == "__main__":
    print([i["id"] for i in write()])
