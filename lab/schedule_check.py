"""Reopen old observations under one fixed, externally produced schedule snapshot."""

import argparse
import json
from collections import Counter
from pathlib import Path

from secondwind.schedules import ROOT as URL
from secondwind.schedules import (
    SCHEDULE_LIMIT,
    canonical_path,
    check,
    download,
    extract,
    mappings,
    read_small,
    solution,
    validate_extract,
)
from secondwind.sky import analyse

from .photometry import ROOT
from .sky import inputs

PATH = ROOT / "inputs" / "schedule-2026-12-28.json"
MAP = ROOT / "examples" / "targets.csv"
NAME = "schedule.json"


def verify_source(source):
    original = validate_extract(json.loads(read_small(PATH)))
    rev, when = original["revision"], original["date"]
    raw = (
        download(URL + rev + "/" + canonical_path(when), SCHEDULE_LIMIT)
        if source == "online"
        else Path(source).read_bytes()
    )
    check(
        extract(raw, rev, when, mappings(MAP)) == original,
        "Timing facts or schedule source changed.",
    )
    print("Reproduced the dated extract from", len(raw), "bytes.")


def run():
    data = validate_extract(json.loads(read_small(PATH)))
    captures = {
        planet: solution(data, key, (target, planet))
        for key, (target, planet) in mappings(MAP).items()
    }
    old = json.loads((ROOT / "results" / "sky.json").read_text())
    summary = {"input": data["digest"], "date": data["date"], "records": captures}
    for strict, label in ((False, "accepted"), (True, "flag_zero")):
        stars = list(inputs(strict))
        by_star = {}
        changes = {}
        controls = []
        check(
            list(captures) == [r["name"] for r in stars],
            "The map diverges from the original study.",
        )
        for star in stars:
            name, light = star["name"], star["light"]
            for other, e in captures.items():
                if other == name:
                    z = analyse(light, e["orbit"])
                    by_star[name] = z
                    before = old[label]["cases"][name]
                    if z["verdict"] != before["verdict"]:
                        changes[name] = [before["verdict"], z["verdict"]]
                else:
                    # Permute labels only for an explicit negative control in this script.
                    orbit = dict(e["orbit"], target=light["target"])
                    controls.append(dict(star=name, timing=other, **analyse(light, orbit)))
        stats = dict(
            matched=dict(Counter(z["verdict"] for z in by_star.values())),
            mismatched=dict(Counter(z["verdict"] for z in controls)),
            changes=changes,
        )
        summary[label] = dict(cases=by_star, controls=controls, **stats)
        print(label, stats, flush=True)
        for name, z in by_star.items():
            print(
                name,
                len(z["indices"]),
                z["visits"],
                z["depth_mmag"],
                z["tail"],
                z["robust5"],
                z["verdict"],
                flush=True,
            )
    dest = ROOT / "results" / NAME
    generated = json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if dest.exists() and dest.read_text() != generated:
        raise ValueError("The stored schedule study differs. Inspect in a separate copy.")
    if not dest.exists():
        dest.write_text(generated)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify-source", metavar="CSV_OR_online")
    a = cli.parse_args()
    if a.verify_source:
        verify_source(a.verify_source)
    else:
        run()
