"""Prepare disjoint station-years and reveal outcomes only for the source year."""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from io import StringIO
from itertools import islice
from pathlib import Path
from struct import iter_unpack, pack

from secondwind.triage import MISSING, signature

from .followup import confirmation, score
from .prepare import COLUMNS, ROOT, SITES, packets

OUT = ROOT.parent / "results" / "chronological"
YEARS = {"source": (2014, SITES[8:]), "later": (2016, SITES[:8])}
IDENTITY = ("site", "channel", "packet", "signature")
SIZES = ("old", "position", "scale", "joint", "always")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def store(path, blob):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        if path.read_bytes() != blob:
            raise ValueError(
                f"Refusing to replace a different copy of {path.name}. Rebuild in a fresh copy."
            )
    else:
        path.write_bytes(blob)


def write_json(path, obj, compact=False):
    args = dict(separators=(",", ":")) if compact else dict(indent=2)
    store(path, (json.dumps(obj, sort_keys=True, **args) + "\n").encode())


def write_rows(path, rows):
    if not rows:
        raise ValueError("No qualifying inputs.")
    data = StringIO()
    writer = csv.DictWriter(data, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    store(path, data.getvalue().encode())


def assemble(folder):
    known = json.loads((ROOT / "packets.json").read_text())
    summary = {}
    for cohort, (year, sites) in YEARS.items():
        start = datetime(year, 3, 1)
        skip = (start - datetime(2013, 3, 1)).days * 24
        blob = bytearray()
        for name in sites:
            path = folder / (name + ".csv")
            if digest(path) != known["stations"][name]["sha256"]:
                raise ValueError("Station source changed.")
            block = {c: [] for c in COLUMNS}
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = csv.DictReader(f)
                for j, row in enumerate(islice(rows, skip, skip + 8704)):
                    selected = datetime(*(int(row[k]) for k in ("year", "month", "day", "hour")))
                    if row["station"] != name or start + timedelta(hours=j) != selected:
                        raise ValueError("Unexpected station or grid.")
                    for var in COLUMNS:
                        raw = row[var]
                        if raw == "NA":
                            word = MISSING
                        else:
                            val = Decimal(raw) * known["scale"][var]
                            word = int(val.to_integral_value(rounding=ROUND_HALF_UP))
                            if not MISSING < word <= 32767:
                                raise ValueError("Channel outside the 16-bit range.")
                        block[var].append(word)
            for c in COLUMNS:
                blob.extend(pack("<8704h", *block[c]))
            print(year, name, flush=True)
        path = ROOT / (cohort + ".i16")
        store(path, blob)
        summary[cohort] = dict(
            sha256=digest(path),
            stations=sites,
            offset_hours=skip,
            first=start.isoformat(),
            packets=len(blob) // 256,
        )
    write_json(ROOT / "years.json", summary)


def records(cohort):
    if cohort == "feedback":
        yield from confirmation()
        return
    year, sites = YEARS[cohort]
    meta = json.loads((ROOT / "years.json").read_text())[cohort]
    data = (ROOT / (cohort + ".i16")).read_bytes()
    if sha256(data).hexdigest() != meta["sha256"] or len(data) != len(sites) * 68 * 8 * 256:
        raise ValueError("Unexpected station-year input")
    words = iter_unpack("<128h", data)
    for site in sites:
        for sensor in COLUMNS:
            for i in range(68):
                yield site, sensor, i, next(words)


def population(cohort):
    """Exclude known payloads before looking at new encoder outcomes."""
    prior = {signature(words) for *_, words in packets("train")}
    if cohort != "source":
        prior.update(signature(words) for *_, words in records("source"))
    if cohort == "later":
        prior.update(signature(words) for *_, words in records("feedback"))
    earlier_test = (
        {signature(words) for *_, words in packets("test")} if cohort == "later" else set()
    )
    seen = set()
    stats = Counter()
    result = []
    for site, c, i, w in records(cohort):
        stats["packets"] += 1
        if MISSING not in w:
            continue
        stats["with_gaps"] += 1
        s = signature(w)
        if s in prior:
            stats["seen_earlier"] += 1
        elif s in earlier_test:
            stats["seen_other_sites"] += 1
        elif s in seen:
            stats["duplicate"] += 1
        else:
            seen.add(s)
            result.append((dict(site=site, channel=c, packet=i, signature=s), w))
    stats["distinct_with_gaps"] = len(result)
    return result, {
        k: stats[k]
        for k in (
            "packets",
            "with_gaps",
            "seen_earlier",
            "seen_other_sites",
            "duplicate",
            "distinct_with_gaps",
        )
    }


def open_source():
    cases, counts = population("source")
    rows = []
    for j, (ref, words) in enumerate(cases):
        if not j % 50:
            print("2014 source measurements", j, "of", len(cases), flush=True)
        r = score(words)
        if r:
            rows.append({**ref, **{k: r[k] for k in SIZES}})
    write_rows(OUT / "source.csv", rows)
    write_json(OUT / "source.json", {**counts, "eligible": len(rows)})
    print("2014 eligible", len(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--assemble", type=Path, metavar="CSV_FOLDER")
    opt = cli.parse_args()
    if opt.assemble:
        assemble(opt.assemble)
    else:
        open_source()
