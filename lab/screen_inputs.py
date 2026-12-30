"""Reconstruct blinded panels from pinned public JARVIS submission archives.

Only --download accesses a network. Never import or execute upstream code.
"""

from __future__ import annotations

import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from io import BytesIO, StringIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from secondwind.partial import Panel, Row
from secondwind.schema import check

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".work/arrival/sources"
VERSION = "57afc55f94c8a6f4562f73a3173968cd4b2f83b1"
URL = "https://raw.githubusercontent.com/usnistgov/jarvis_leaderboard/" + VERSION + "/"


def get(entry, folder, download):
    path = folder / (entry["blob"] + ".zip")
    if path.exists():
        check(path.is_file() and not path.is_symlink(), "Expected a regular benchmark file.")
        raw = path.read_bytes()
    else:
        check(download, "Missing JARVIS input. Supply --folder or opt in with --download.")
        with urlopen(URL + entry["path"], timeout=50) as f:
            raw = f.read(entry["size"] + 1)
    identity = hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()
    check(
        len(raw) == entry["size"] and identity == entry["blob"], "Changed input " + entry["path"]
    )
    with ZipFile(BytesIO(raw)) as z:
        info = z.infolist()
        check(len(info) == 1 and info[0].file_size <= 12_000_000, "Unexpected archive structure.")
        text = z.read(info[0]).decode("utf-8-sig")
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    return text


def tick(value):
    try:
        x = Decimal(str(value))
        if not x.is_finite():
            return None
        return round(Fraction(x) * 1000000)
    except InvalidOperation:
        return None


def readings(t, folder, download):
    def unique(pairs):
        d = dict(pairs)
        check(len(d) == len(pairs), "Duplicate benchmark key.")
        return d

    reference = json.loads(
        get(t["truth"], folder, download), object_pairs_hook=unique, parse_float=str
    )["test"]
    names = []
    by_method = {}
    for candidate in t["models"]:
        name = candidate["name"]
        names.append(name)
        body = csv.DictReader(StringIO(get(candidate, folder, download), newline=""))
        check(
            body.fieldnames in (["id", "prediction"], ["id", "target", "prediction"]),
            "Unknown submission schema.",
        )
        items = {}
        for row in body:
            key = row["id"]
            check(
                key and key not in items and None not in row,
                "Duplicate or malformed submission key.",
            )
            items[key] = row["prediction"]
        by_method[name] = items
    return reference, names, by_method


def prepare(entries, columns, arrival):
    # entries are (id, group, observation, vector of estimators). Set the
    # acceptance rule from the earlier methods only.
    budgets = {}
    widths = {}
    for g in sorted({r[1] for r in entries}):
        members = [r for r in entries if r[1] == g]
        best = min(sum(abs(r[3][k] - r[2]) for r in members) for k in columns)
        base, remainder = divmod(9 * best // 10, len(members))
        amounts = [base + int(i < remainder) for i in range(len(members))]
        budgets.update({r[0]: amounts[i] for i, r in enumerate(members)})
        widths[g] = max(1, best // len(members))
    answers = {}
    material = []
    for label, g, actual, estimates in entries:
        y = estimates[arrival]
        answers[label] = y
        coarse = y // widths[g] * widths[g]
        material.append(
            Row(
                label,
                g,
                actual,
                budgets[label],
                tuple(estimates[i] for i in columns),
                (coarse, coarse + widths[g]),
            )
        )
    return material, answers


def blind(case, labels, entries, columns, arrival):
    methods = tuple(labels[j] for j in (*columns, arrival))
    rows, truth = prepare(entries, columns, arrival)
    from dataclasses import replace

    for mode in ("missing", "coarse"):
        panel = Panel(
            methods,
            "budget",
            tuple(replace(r, trial=None) if mode == "missing" else r for r in rows),
        )
        yield case, mode, panel, truth


def materials(t, folder, download, account):
    ref, names, by = readings(t, folder, download)
    task = t["property"]
    kept = []
    bad = 0
    for key, y in ref.items():
        outcome = tick(y)
        estimates = tuple(tick(by[m].get(key)) for m in names)
        if outcome is None or None in estimates:
            bad += 1
            continue
        kept.append((key, outcome, estimates))
    kept.sort(key=lambda k: hashlib.sha256(("wind-evaluation/1/" + k[0]).encode()).hexdigest())
    blocks = min(3, len(kept) // 40)
    account[task] = {
        "source": len(ref),
        "removed": bad,
        "blocks": blocks,
        "not_selected": len(kept) - 40 * blocks,
        "extra": sum(len(set(items) - set(ref)) for items in by.values()),
        "missing": sum(len(set(ref) - set(items)) for items in by.values()),
        "nonfinite": {
            name: sum(tick(v) is None for v in items.values()) for name, items in by.items()
        },
    }
    for block in range(blocks):
        part = kept[40 * block : 40 * (block + 1)]
        low = {r[0] for r in sorted(part, key=lambda k: (k[1], k[0]))[:20]}
        entries = [(k, "lower" if k in low else "upper", y, v) for k, y, v in part]
        for cols, other in [((0, 1, 2), (3, 4, 5)), ((3, 4, 5), (0, 1, 2))]:
            for new in other:
                label = f"{task}/{block}/{names[new]}"
                yield from blind(label, names, entries, cols, new)


def laboratory(t, folder, download, account):
    ref, names, by = readings(t, folder, download)
    check(list(ref) == ["RM-8852"] and len(names) == 12, "Unexpected laboratory panel.")
    values = [ref["RM-8852"], *(by[n]["RM-8852"] for n in names)]
    grid = [tuple(map(tick, v.split(";"))) for v in values]
    check(all(len(g) == 119 and None not in g for g in grid), "Check the common coordinate grid.")
    entries = [
        ("point-" + str(i + 1), "first" if i < 60 else "last", y, others)
        for i, (y, *others) in enumerate(zip(*grid, strict=True))
    ]
    account[t["property"]] = {"coordinates": 119, "labs": len(names)}
    for new, name in enumerate(names):
        columns = tuple((new - k) % len(names) for k in (3, 2, 1))
        yield from blind(f"co2_RM_8852/0/{name}", names, entries, columns, new)


def panels(folder=SOURCE, download=False, account=None):
    if account is None:
        account = {}
    for fn in ("arrival-sources", "arrival-labs"):
        doc = json.loads((ROOT / "docs" / (fn + ".json")).read_text())
        check(
            doc["commit"] == VERSION and doc["repository"] == "usnistgov/jarvis_leaderboard",
            "Wrong archive revision.",
        )
        if fn == "arrival-labs":
            yield from laboratory(doc, folder, download, account)
        else:
            for item in doc["tasks"]:
                yield from materials(item, folder, download, account)
