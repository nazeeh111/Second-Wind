"""Test both outlying schedule clocks against measurements in earlier source tables."""

import csv
import json
from fractions import Fraction

from secondwind.bounds import PARAMS, exact, separate
from secondwind.sky import analyse

from .photometry import ROOT
from .sky import inputs


def difference(reference, other):
    old = exact(reference["epoch"])
    new = exact(other["epoch"])
    p = exact(other["period"])
    n = round((old - new) / p)
    gap = abs((new + n * p) - old) - (exact(reference["duration"]) + exact(other["duration"])) / 2
    return dict(
        cycles=n,
        epoch_difference_days=float(new - old),
        offset_hours=float((new + n * p - old) * 24),
        gap_hours=float(gap * 24),
    )


def audit():
    schedule = json.loads((ROOT / "results/schedule.json").read_text())
    samples = {s["name"]: s for s in inputs()}
    filtered = {s["name"]: s for s in inputs(True)}
    differences = {
        name: difference(s["orbit"], schedule["records"][name]["orbit"])
        for name, s in samples.items()
    }
    selected = {name for name, r in differences.items() if r["gap_hours"] > 0}
    with (ROOT / "inputs/clock-sources.csv").open(newline="") as f:
        entries = list(csv.DictReader(f))
    if len(entries) != len(selected) or {r["name"] for r in entries} != selected:
        raise ValueError("Missing or unexpected outlying clock.")
    report = {"comparison": differences, "cases": {}}
    for row in entries:
        name = row["name"]
        sample = samples[name]
        clock = {k: float(row[k]) for k in PARAMS}
        clock["target"] = "HIP " + row["hip"]
        errors = {k: float(row[k + "_error"]) for k in PARAMS}
        fixed = sample["orbit"]
        if fixed["period"] != clock["period"] or any(
            Fraction(row[k]) != exact(clock[k]) or Fraction(row[k + "_error"]) != exact(errors[k])
            for k in PARAMS
        ):
            raise ValueError("Unexpected clock precision or period.")
        epochs = dict(fixed, epoch=clock["epoch"])
        case = dict(
            old=fixed,
            alternative=clock,
            reference_only=epochs,
            errors=errors,
            url=row["source"],
            compared_to_printed=difference(fixed, clock),
            schedule_at_source=difference(clock, schedule["records"][name]["orbit"]),
        )
        for key, light in (("accepted", sample["light"]), ("flag_zero", filtered[name]["light"])):
            runs = {
                k: analyse(light, c)
                for k, c in (("printed", fixed), ("epoch_only", epochs), ("earlier", clock))
            }
            bounds = [
                separate(light, fixed, clock, errors, m, minutes)
                for m, minutes in ((0, 0), (1, 0), (3, 0), (3, 10))
            ]
            for b in bounds:
                if (
                    not set(b["must_include"])
                    <= set(runs["earlier"]["indices"])
                    <= set(b["could_include"])
                ):
                    raise ValueError("The baseline membership violates the error envelope.")
                if b["disjoint"] and set(b["could_include"]) & set(runs["printed"]["indices"]):
                    raise ValueError("Overlapping windows reported disjoint.")
            case[key] = dict(
                screens=runs,
                bounds=bounds,
                first_date=light["points"][0][0],
                last_date=light["points"][-1][0],
            )
        report["cases"][name] = case
    return report


if __name__ == "__main__":
    findings = audit()
    for name, r in findings["cases"].items():
        print(name, r["compared_to_printed"], r["schedule_at_source"])
        for k in ("accepted", "flag_zero"):
            print(
                k,
                [
                    (m, len(a["indices"]), a["visits"], a["depth_mmag"], a["tail"])
                    for m, a in r[k]["screens"].items()
                ],
            )
            print(
                [
                    (
                        b["checked_windows"],
                        b["conservative_minimum_gap_hours"],
                        len(b["must_include"]),
                        len(b["could_include"]),
                    )
                    for b in r[k]["bounds"]
                ]
            )
    dest = ROOT / "results/clock-sources.json"
    text = json.dumps(findings, indent=2, sort_keys=True) + "\n"
    if dest.exists():
        if dest.read_text() != text:
            raise ValueError("Clock audit differs from the saved results.")
    else:
        dest.write_text(text)
