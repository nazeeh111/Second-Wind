"""Build the redistributable 16-bit device inputs using the published CSV files."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import struct
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen

SITES = ("Aotizhongxin Changping Dingling Dongsi Guanyuan Gucheng Huairou "
         "Nongzhanguan Shunyi Tiantan Wanliu Wanshouxigong").split()
COLUMNS = "TEMP DEWP PRES RAIN WSPM PM2.5 PM10 CO".split()
ORIGIN = ("https://raw.githubusercontent.com/KM-drago/"
          "Beijing-Multi-Site-Air-Quality-Data/main/PRSA_Data_{}_20130301-20170228.csv")
ROOT = Path(__file__).resolve().parents[1] / "inputs"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def prepare(folder, download=False):
    manifest = ROOT / "packets.json"
    known = json.loads(manifest.read_text()) if manifest.exists() else None
    meta = {"doi": "10.24432/C5RK5G", "origin": ORIGIN, "columns": COLUMNS, "stations": {},
            "words": 128, "missing": -32768, "scale": {c: 1 if c == "CO" else 10 for c in COLUMNS}}
    streams = {"train": bytearray(), "test": bytearray()}
    for i, site in enumerate(SITES):
        path = folder / (site + ".csv")
        if download and not path.exists():
            folder.mkdir(exist_ok=True, parents=True)
            with urlopen(ORIGIN.format(site), timeout=60) as src:
                blob = src.read(4_000_000)
            if known and digest(blob) != known["stations"][site]["sha256"]:
                raise ValueError("Source changed at " + site)
            path.write_bytes(blob)
        raw_digest = digest(path.read_bytes())
        start = dt.datetime(2013 if i < 8 else 2016, 3, 1)
        period = "train" if i < 8 else "test"
        vals = {c: [] for c in COLUMNS}
        rounded, missing = Counter(), Counter()
        with path.open(newline="", encoding="utf-8-sig") as f:
            for k, row in enumerate(csv.DictReader(f)):
                date = dt.datetime(*(int(row[c]) for c in ("year", "month", "day", "hour")))
                if date != dt.datetime(2013, 3, 1) + dt.timedelta(hours=k) or row["station"] != site:
                    raise ValueError(f"Unexpected grid at {site} row {k}")
                if not start <= date < start + dt.timedelta(hours=68 * 128):
                    continue
                for c, out in vals.items():
                    if row[c] == "NA":
                        out.append(-32768)
                        missing[c] += 1
                        continue
                    units = Decimal(row[c]) * meta["scale"][c]
                    value = int(units.to_integral_value(rounding=ROUND_HALF_UP))
                    if not -32768 < value < 32768:
                        raise ValueError((c, units))
                    if units != value:
                        rounded[c] += 1
                    out.append(value)
        if k + 1 != 35064 or {len(v) for v in vals.values()} != {8704}:
            raise ValueError("Incomplete grid")
        for out in vals.values():
            streams[period].extend(struct.pack("<8704h", *out))
        meta["stations"][site] = {"sha256": raw_digest, "split": period,
                                   "start": start.isoformat(), "rounded": dict(rounded),
                                   "missing": dict(missing)}
        print(site, period, sum(rounded.values()), "rounded,", sum(missing.values()), "missing")
    meta["digests"] = {k: digest(v) for k, v in streams.items()}
    if known and meta != known:
        raise ValueError("Rebuilt inputs differ from archive")
    for split, blob in streams.items():
        out = ROOT / (split + ".i16")
        if out.exists() and out.read_bytes() != blob:
            raise ValueError("Different payload already exists")
        if not out.exists():
            out.write_bytes(blob)
    if not known:
        manifest.write_text(json.dumps(meta, indent=2, sort_keys=True) + chr(10))
    print(meta["digests"])


def packets(split):
    meta = json.loads((ROOT / "packets.json").read_text())
    blob = (ROOT / (split + ".i16")).read_bytes()
    if digest(blob) != meta["digests"][split]:
        raise ValueError("Corrupt source packets")
    words = struct.iter_unpack("<128h", blob)
    for site in SITES:
        if meta["stations"][site]["split"] == split:
            for c in meta["columns"]:
                for i in range(68):
                    yield site, c, i, next(words)
    if next(words, None) is not None:
        raise ValueError("Unexpected input length")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=Path(".work"))
    cli.add_argument("--download", action="store_true")
    a = cli.parse_args()
    prepare(a.folder, a.download)
