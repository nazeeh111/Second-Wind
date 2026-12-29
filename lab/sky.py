"""Run the nine historical screens and the predeclared cross-target negative controls."""

import csv
import json
from collections import Counter
from hashlib import sha256
from .photometry import ROOT, INPUT, catalogue
from secondwind.sky import analyse


def inputs(strict=False):
    path = INPUT / "photometry.csv"
    metadata = json.loads((INPUT / "photometry.json").read_text())
    if sha256(path.read_bytes()).hexdigest() != metadata["extracted_sha256"]:
        raise ValueError("The light curves have changed.")
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for entry in catalogue():
        hip = entry["hip"]
        points = [
            [float(r["bjd"]), float(r["magnitude"])]
            for r in rows
            if r["hip"] == hip and r["accepted"] == "1" and (not strict or r["flag"] == "0")
        ]
        if not strict and len(points) != metadata["files"][hip]["accepted"]:
            raise ValueError("Missing observations.")
        target = "HIP " + hip
        yield {
            "name": entry["name"],
            "light": {"target": target, "band": "Hp", "points": points},
            "orbit": dict(
                target=target,
                epoch=float(entry["epoch_bjd"]),
                period=float(entry["period_days"]),
                duration=float(entry["duration_days"]),
            ),
        }


def experiment(strict):
    data = list(inputs(strict))
    result = {}
    controls = []
    for star in data:
        s = star["name"]
        light = star["light"]
        result[s] = analyse(light, star["orbit"])
        for other in data:
            if s == other["name"]:
                continue
            # Deliberate permutation of numeric timings, only in this offline test.
            # Keep both true names and never submit the artificial pairing to a journal.
            timing = dict(other["orbit"], target=light["target"])
            control = analyse(light, timing)
            controls.append(dict(star=s, timing=other["name"], **control))
    stats = lambda items: dict(Counter(x["verdict"] for x in items))
    return dict(
        matched=stats(result.values()), mismatched=stats(controls), cases=result, controls=controls
    )


def run():
    reports = {}
    for strict in (False, True):
        result = experiment(strict)
        label = "flag_zero" if strict else "accepted"
        reports[label] = result
        print(label, result["matched"], result["mismatched"])
        for name, row in result["cases"].items():
            print(
                name,
                row["points"],
                len(row["indices"]),
                row["visits"],
                row["depth_mmag"],
                row["tail"],
                row["robust5"],
                row["edge_seconds"],
                row["verdict"],
            )
    (ROOT / "results" / "sky.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    run()
