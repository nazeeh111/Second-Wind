"""Exploratory contrasts after two schedule decisions changed. These are never trial receipts."""

import json
from decimal import Decimal

from secondwind.sky import analyse

from .photometry import ROOT
from .sky import inputs

FACTORS = ("epoch", "period", "duration")


def contrasts(light, first, last):
    if not (light["target"] == first["target"] == last["target"]):
        raise ValueError("Mismatched stars.")
    t0, t1, p1 = map(lambda v: Decimal(str(v)), [first["epoch"], last["epoch"], last["period"]])
    cycles = int(((t0 - t1) / p1).to_integral_value())
    matching = t1 + p1 * cycles
    moved = dict(last, epoch=float(matching))
    scores = {}
    for mask in range(8):
        fields = [name for j, name in enumerate(FACTORS) if mask & (1 << j)]
        candidate = dict(first, **{k: moved[k] for k in fields})
        scores[mask] = dict(fields=fields, orbit=candidate, result=analyse(light, candidate))
    full = analyse(light, last)
    check = scores[7]["result"]
    for label in ("indices", "tail", "depth_mmag", "verdict", "visits", "robust5", "score"):
        if full[label] != check[label]:
            raise ValueError("Changing the origin by whole cycles affected the diagnostic.")
    goal = full["verdict"]
    matches = [m for m, r in scores.items() if r["result"]["verdict"] == goal]
    minimal = [m for m in matches if not any(k != m and k & m == k for k in matches)]
    return dict(
        cycles=cycles,
        offset_hours=float((matching - t0) * 24),
        minimal=minimal,
        tests=list(scores.values()),
    )


def run():
    older = json.loads((ROOT / "results" / "sky.json").read_text())
    schedule = json.loads((ROOT / "results" / "schedule.json").read_text())
    out = dict(
        status="Exploratory diagnostic. Intermediate combinations are hypothetical timing inputs."
    )
    for strict, label in ((False, "accepted"), (True, "flag_zero")):
        rows = {}
        for star in inputs(strict):
            name = star["name"]
            new = schedule["records"][name]["orbit"]
            report = contrasts(star["light"], star["orbit"], new)
            if report["tests"][0]["result"] != older[label]["cases"][name]:
                raise ValueError("Original endpoint mismatch.")
            if name in schedule[label]["changes"]:
                print(
                    label,
                    name,
                    report["minimal"],
                    [
                        (str(t["fields"]), t["result"]["visits"], t["result"]["tail"])
                        for t in report["tests"]
                    ],
                    flush=True,
                )
            rows[name] = report
        out[label] = rows
    text = json.dumps(out, indent=2, sort_keys=True) + "\n"
    dest = ROOT / "results" / "clock-diagnostic.json"
    if dest.exists():
        if dest.read_text() != text:
            raise ValueError("Original timing comparison changed.")
    else:
        dest.write_text(text)


if __name__ == "__main__":
    run()
