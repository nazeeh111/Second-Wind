"""Stress the frozen ordering rule on four other properties and a named reference."""

import argparse
import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path

from secondwind.partial import Panel
from secondwind.schema import check

from .early_study import run, write
from .screen_inputs import ROOT, SOURCE, VERSION, materials, prepare, readings, tick


def lookup(name):
    obj = json.loads((ROOT / "docs" / (name + ".json")).read_text())
    check(
        obj["commit"] == VERSION and obj["repository"] == "usnistgov/jarvis_leaderboard",
        "Wrong data source.",
    )
    return obj["tasks"]


def stream(folder, download, details):
    locked = json.loads((ROOT / "docs/arrival-lock.json").read_text())
    for name, digest in locked["files"].items():
        check(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest,
            "Earlier measurement policy changed.",
        )
    used = set()
    for task in lookup("arrival-sources"):
        for _, _, panel, _ in materials(task, folder, download, {}):
            used.update(r.id for r in panel.rows)
    details["earlier_ids"] = len(used)
    for task in lookup("transfer-sources"):
        ref, names, by = readings(task, folder, download)
        prop = task["property"]
        selected = []
        for key, y in ref.items():
            if key in used:
                continue
            row = (key, "All", tick(y), tuple(tick(by[m].get(key)) for m in names))
            if row[2] is not None and None not in row[3]:
                selected.append(row)
        selected.sort(
            key=lambda r: hashlib.sha256(("wind-replay/2/" + prop + "/" + r[0]).encode()).digest()
        )
        overlapping = len(used & set(ref))
        details[prop] = {
            "source": len(ref),
            "earlier": overlapping,
            "invalid": len(ref) - overlapping - len(selected),
            "blocks": len(selected) // 40,
            "unused_tail": len(selected) % 40,
            "missing": sum(len(set(ref) - set(values)) for values in by.values()),
            "extra": sum(len(set(values) - set(ref)) for values in by.values()),
        }
        print(prop, details[prop], flush=True)
        for block in range(len(selected) // 40):
            raw = selected[40 * block : 40 * block + 40]
            entrant = block % 6
            previous = (0, 1, 2) if entrant >= 3 else (3, 4, 5)
            target = (entrant // 3) * 3 + (entrant + 1) % 3
            check(
                target != entrant and target not in previous,
                "Competitor cannot enter the library.",
            )
            rows, truth = prepare(raw, previous, entrant)
            columns = tuple(names[k] for k in (*previous, entrant))
            case = f"{prop}/{block}/{names[entrant]}"
            for regime in ("missing", "coarse"):
                yield (
                    case,
                    regime,
                    Panel(
                        columns,
                        "reference",
                        tuple(
                            replace(
                                r,
                                target=src[3][target],
                                trial=r.trial if regime == "coarse" else None,
                            )
                            for r, src in zip(rows, raw, strict=True)
                        ),
                    ),
                    truth,
                )


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=SOURCE)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    details = {}
    results, records = run(stream(args.folder, args.download, details), details)
    folder = ROOT / ".work/arrival"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / "transfer-traces.json"
    write(path, records)
    results["trace_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(ROOT / "results/transfer-screen.json", results)
