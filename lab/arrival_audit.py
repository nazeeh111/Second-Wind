"""Independent archive joins and cost accounting for the partial-reading study.

    python3 -B -m lab.arrival_audit --folder PATH
    node tests/screen.cjs --study
    python3 -B -m lab.arrival_audit --verify-browser

The private interchange contains source values. Never include .work in a release.
"""

import argparse
import csv
import hashlib
import io
import json
import os
from collections import Counter
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".work/arrival"


def require(condition):
    if not condition:
        raise ValueError("The screen replay did not match the saved evidence.")


def read(name):
    return json.loads((ROOT / name).read_bytes())


def fixed(v):
    return int((Decimal(str(v)) * 1000000).to_integral_value(rounding=ROUND_HALF_EVEN))


def csvnum(v):
    return format(Decimal(v) / 1000000, "f")


def unbox(folder, entry):
    p = folder / (entry["blob"] + ".zip")
    raw = p.read_bytes()
    require(len(raw) == entry["size"])
    require(
        hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        == entry["blob"]
    )
    with ZipFile(io.BytesIO(raw)) as archive:
        (filename,) = archive.namelist()
        return archive.read(filename).decode("utf-8-sig")


def bench(folder, task):
    obs = json.loads(unbox(folder, task["truth"]), parse_float=Decimal)["test"]
    methods = {}
    for model in task["models"]:
        text = unbox(folder, model)
        records = list(csv.DictReader(io.StringIO(text)))
        lookup = {r["id"]: r["prediction"] for r in records}
        require(len(records) == len(obs) and set(lookup) == set(obs))
        methods[model["name"]] = lookup
    return obs, methods


def material(folder, task):
    reference, methods = bench(folder, task)
    order = sorted(
        reference,
        key=lambda k: hashlib.sha256(b"wind-evaluation/1/" + k.encode()).digest(),
    )
    labels = list(methods)
    for j in range(min(3, len(order) // 40)):
        group = order[j * 40 : j * 40 + 40]
        measured = {k: fixed(reference[k]) for k in group}
        low = set(sorted(group, key=lambda s: (measured[s], s))[:20])
        for ix, new in enumerate(labels):
            previous = labels[:3] if ix >= 3 else labels[3:]
            cases = [
                (
                    k,
                    "lower" if k in low else "upper",
                    measured[k],
                    *[fixed(methods[m][k]) for m in [*previous, new]],
                )
                for k in group
            ]
            yield task["property"] + "/" + str(j) + "/" + new, previous + [new], cases


def labs(folder, task):
    reference, methods = bench(folder, task)
    labels = list(methods)
    for j, label in enumerate(labels):
        selected = [labels[(j + offset) % 12] for offset in range(-3, 1)]
        values = [
            list(map(fixed, k["RM-8852"].split(";")))
            for k in (reference, *[methods[s] for s in selected])
        ]
        require(all(len(v) == 119 for v in values))
        cases = [
            (f"point-{i + 1}", "first" if i <= 59 else "last", *r)
            for i, r in enumerate(zip(*values, strict=True))
        ]
        yield "co2_RM_8852/0/" + label, selected, cases


def transfer_panels(folder, first):
    """Separate reconstruction of the four-property competitor comparison."""
    seen = {row[0] for _, _, samples in first for row in samples}
    for task in read("docs/transfer-sources.json")["tasks"]:
        y, methods = bench(folder, task)
        names = list(methods)
        prop = task["property"]
        sequence = sorted(
            set(y) - seen,
            key=lambda x: hashlib.sha256(f"wind-replay/2/{prop}/{x}".encode()).digest(),
        )
        for j in range(len(sequence) // 40):
            k = j % 6
            previous = names[:3] if k >= 3 else names[3:]
            new = names[k]
            control = names[[1, 2, 0, 4, 5, 3][k]]
            require(control not in previous + [new])
            group = sequence[40 * j : 40 * j + 40]
            rows = [
                (
                    key,
                    "All",
                    fixed(y[key]),
                    *[fixed(methods[m][key]) for m in [*previous, new, control]],
                )
                for key in group
            ]
            yield f"{prop}/{j}/{new}", previous + [new], rows


def prepare(folder, transfer=False):
    lock = read("docs/arrival-lock.json")
    for name, d in lock["files"].items():
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == d)
    docs = read("docs/arrival-sources.json")
    reference = read(
        "results/transfer-screen.json" if transfer else "results/arrival.json"
    )
    prefix = "transfer-" if transfer else ""
    trace = PRIVATE / (prefix + "traces.json")
    require(hashlib.sha256(trace.read_bytes()).hexdigest() == reference["trace_sha256"])
    logs = read(trace)
    require(len(logs) == (1024 if transfer else 228))
    keyed = {(r["case"], r["regime"]): r for r in logs}
    all_panels = [x for t in docs["tasks"] for x in material(folder, t)]
    if transfer:
        all_panels = transfer_panels(folder, all_panels)
    else:
        all_panels.extend(labs(folder, read("docs/arrival-labs.json")))
    sent = 0
    with (PRIVATE / (prefix + "browser.jsonl")).open("w", encoding="utf8") as out:
        for name, labels, records in all_panels:
            for mode in ("missing", "coarse"):
                expected = keyed.pop((name, mode))
                budgets = {}
                widths = {}
                for g in {r[1] for r in records}:
                    subset = [r for r in records if r[1] == g]
                    least = min(
                        sum(abs(r[j] - r[2]) for r in subset) for j in (3, 4, 5)
                    )
                    target = least * 9 // 10
                    count = len(subset)
                    for i, r in enumerate(subset):
                        budgets[r[0]] = target // count + int(i < target % count)
                        widths[r[0]] = max(1, least // count)
                table = [
                    [
                        "id",
                        "group",
                        "observed",
                        "reference" if transfer else "budget",
                        *labels,
                    ]
                ]
                complete = []
                for key, group, y, a, b, c, z, *ref in records:
                    if transfer:
                        budgets[key] = ref[0]
                    w = widths[key]
                    start = z - (z % w)
                    placeholder = (
                        "?"
                        if mode == "missing"
                        else csvnum(start) + ".." + csvnum(start + w)
                    )
                    table.append(
                        [
                            key,
                            group,
                            *map(csvnum, (y, budgets[key], a, b, c)),
                            placeholder,
                        ]
                    )
                    complete.append(csvnum(z))
                csvtext = "".join(",".join(t) + "\n" for t in table)
                payload = {"csv": csvtext, "actual": complete, "expected": expected}
                out.write(json.dumps(payload, separators=(",", ":")) + "\n")
                sent += 1
    require(not keyed)
    print("Reconstructed", sent, "panels from the original archive.")
    for mode in ("missing", "coarse"):
        groups = reference["evaluations"][mode]
        for task, summary in {
            "materials": groups["materials"],
            **groups["tasks"],
        }.items():
            rows = [
                item
                for item in logs
                if item["regime"] == mode
                and (
                    (
                        task == "materials"
                        and not item["case"].startswith("co2_RM_8852/")
                    )
                    or item["case"].startswith(task + "/")
                )
            ]
            live = [r for r in rows if r["state"] != "already"]
            require(len(rows) == summary["panels"] and len(live) == summary["eligible"])
            require(len(rows) - len(live) == summary["already"])
            require(Counter(r["state"] for r in live) == Counter(summary["answers"]))
            require(sum(r["rows"] for r in live) == summary["rows"])
            for name, values in summary["policies"].items():
                scores = [t["scores"][name] for t in live]
                costs = [len(o["rows"]) for o in scores]
                require(
                    all(
                        x["state"] == r["state"]
                        and len(set(x["rows"])) == c
                        and x["revealed"] == c
                        for x, r, c in zip(scores, live, costs, strict=True)
                    )
                )
                require(
                    values
                    == {
                        "revealed": sum(costs),
                        "zero": costs.count(0),
                        "limit": 0,
                        "early": sum(
                            c < r["rows"] for c, r in zip(costs, live, strict=True)
                        ),
                    }
                )
    print("Verified decisions, costs and exclusions across all groups.")


def verify_browser(transfer=False):
    from secondwind.partial import read_panel
    from secondwind.screenproof import verify

    counts = Counter()
    prefix = "transfer-" if transfer else ""
    for line in (PRIVATE / (prefix + "browser-proofs.jsonl")).read_text().splitlines():
        item = json.loads(line)
        state = verify(read_panel(item["csv"]), item["certificate"])
        counts[state] += 1
    require(counts.total() == (1024 if transfer else 228))
    print("Verified", counts.total(), "browser certificates.", dict(counts))


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=PRIVATE / "sources")
    cli.add_argument("--verify-browser", action="store_true")
    cli.add_argument("--transfer", action="store_true")
    args = cli.parse_args()
    if args.verify_browser:
        verify_browser(args.transfer)
    else:
        prepare(args.folder, args.transfer)
