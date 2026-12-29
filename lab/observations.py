"""Reconstruct a public transit replay in .work, only on explicit request."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from secondwind.schedules import ROOT as SCHEDULE_URL
from secondwind.schedules import (
    SCHEDULE_LIMIT,
    canonical_path,
    download,
    extract,
    mappings,
)
from secondwind.transits import read_source

from .photometry import ORIGIN, ROOT

DATE = "2026-12-28"
REVISION = "2c13053fb2f486f2268f1b3222816df0e764f583"
SCHEDULE_SHA = "b057d22e88f752e485b9fefd361f636deb6866e17314e8be79f13e9bf246ddec"


def build(folder, fetch=False):
    meta = json.loads((ROOT / "inputs/photometry.json").read_text())
    names = mappings(ROOT / "examples/targets.csv")
    if meta["origin"] != ORIGIN:
        raise ValueError("Unknown observation source.")

    def obtain(name, url, digest, limit):
        path = folder / name
        if path.is_file():
            raw = path.read_bytes()
        elif fetch:
            raw = download(url, limit)
        else:
            raise FileNotFoundError(
                f"Missing {name}. Use --download to retrieve the public sources."
            )
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Source changed for {name}. No new observation was installed.")
        return raw

    targets = {}
    for target, planet in names.values():
        number = target.removeprefix("HIP ")
        m = meta["files"][number]
        name = f"HIP{int(number):07d}_1.tbl"
        raw = obtain(name, ORIGIN + name, m["sha256"], 100_000)
        pts = []
        for line in raw.decode("ascii").splitlines():
            row = line.strip()
            if row and row[0].isdigit():
                time, value, _, _, use = row.split()
                if use == "1":
                    pts.append([float(time), float(value)])
        if len(pts) != m["accepted"]:
            raise ValueError("Unexpected sample count.")
        obj = dict(
            id="hip-" + number,
            date="1997-12-31",
            target=target,
            band="Hp",
            title="Revisit the archival measurements for " + planet,
            source=ORIGIN + name,
            points=pts,
        )
        read_source(obj, "light")
        targets[obj["id"] + ".light.json"] = obj
    url = SCHEDULE_URL + REVISION + "/" + canonical_path(DATE)
    table = obtain("outputs_20261228.csv", url, SCHEDULE_SHA, SCHEDULE_LIMIT)
    compact = extract(table, REVISION, DATE, names)
    if set(compact["clocks"]) != set(names):
        raise ValueError("A clock is missing.")
    targets["clocks.json"] = compact
    dest = ROOT / ".work" / "observations"
    dest.mkdir(parents=True, exist_ok=True)
    texts = {dest / k: json.dumps(v, indent=2, sort_keys=True) + "\n" for k, v in targets.items()}
    for p, txt in texts.items():
        if p.is_symlink() or (p.exists() and p.read_text() != txt):
            raise ValueError("A different file exists at " + str(p))
    for p, txt in texts.items():
        if not p.exists():
            with p.open("x") as f:
                f.write(txt)
    print(
        "Verified",
        len(targets) - 1,
        "observation files and",
        len(compact["clocks"]),
        "timings in",
        dest,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--folder",
        type=Path,
        default=ROOT / ".work" / "sources",
        help="Optional cache of original .tbl files and outputs_20261228.csv",
    )
    cli.add_argument(
        "--download",
        action="store_true",
        help="Fetch missing public sources from their pinned mirrors",
    )
    args = cli.parse_args()
    build(args.folder, args.download)
