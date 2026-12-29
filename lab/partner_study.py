"""Reproduce the two chronological studies in docs/partners-plan.md.

    python3 -B -m lab.partner_study freeze --download
    python3 -B -m lab.partner_study score

Only explicit --download requests access public files. The data folder and
full proof transcripts are deliberately outside the publication inventory.
"""

import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
from io import StringIO
from pathlib import Path
from urllib.request import urlopen

from secondwind.partners import FailureMemory, Group, choose

ROOT = Path(__file__).resolve().parents[1]
FILES = json.loads((ROOT / "docs/partners-inputs.json").read_text())
CACHE = ROOT / ".work/partners"
DATA = CACHE / "data"
FROZEN = ROOT / "results/partners-frozen.json"
REPORT = ROOT / "results/partners.json"
DNN = tuple(f"DNN {n}" for n in range(1, 5))
LEAR = ("LEAR 56", "LEAR 84", "LEAR 1092", "LEAR 1456")
NAMES = DNN + LEAR
COLUMNS = ("", "Real price", *DNN, "DNN Ensemble", *LEAR, "LEAR Ensemble")
REGIMES = ("first", "last")
SCALE = 1_000_000


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def save(path, data):
    raw = (json.dumps(data, indent=2) + "\n").encode()
    if path.exists():
        ensure(path.read_bytes() == raw, f"Mismatch in {path.name}. Inspect in a fresh copy.")
    else:
        with path.open("xb") as handle:
            handle.write(raw)
    return digest(raw)


def source(f, folder, download=False):
    path = folder / Path(f["path"]).name
    if path.exists():
        raw = path.read_bytes()
    else:
        ensure(download, "Missing input. Supply --folder or opt in with --download.")
        url = f"https://raw.githubusercontent.com/{FILES['repository']}/{FILES['commit']}/{f['path']}"
        with urlopen(url, timeout=60) as stream:
            raw = stream.read(f["size"] + 1)
    header = f"blob {len(raw)}\x00".encode()
    ensure(
        len(raw) == f["size"] and hashlib.sha1(header + raw).hexdigest() == f["sha"],
        f"Input differs from the pinned {f['id']} archive.",
    )
    if not path.exists():
        folder.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(raw)
    return raw


def units(text):
    value = Decimal(text)
    ensure(value.is_finite(), "Missing or non-finite archive value.")
    return int((value * SCALE).to_integral_value(rounding=ROUND_HALF_EVEN))


def series(raw):
    rows = csv.reader(StringIO(raw.decode("utf-8"), newline=""), strict=True)
    ensure(tuple(next(rows)) == COLUMNS, "Unexpected archive columns.")
    result = []
    for n, record in enumerate(rows):
        ensure(len(record) == len(COLUMNS), "Incomplete observation.")
        if not n:
            start = datetime.fromisoformat(record[0])
            ensure(start.hour == start.minute == start.second == 0, "Misaligned first day.")
        ensure(record[0] == str(start + timedelta(hours=n)), "Missing or repeated hour.")
        result.append(tuple(units(v) for v in record[1:]))
    ensure(len(result) == 728 * 24, "Unexpected duration.")
    return result


def windows():
    for start in range(364, 701, 28):
        yield "rolling", start - 84, start, start + 28
    yield "annual", 0, 364, 728


def panel(rows):
    """Build residuals in original column order. Last column is a control."""
    grouped = []
    for hour, key in enumerate(REGIMES):
        values = [r for n, r in enumerate(rows) if (n % 24) // 12 == hour]
        errors = tuple(tuple(v[k] - v[0] for v in values) for k in (1, 2, 3, 4, 6, 7, 8, 9, 5))
        limit = sum(abs(v[10] - v[0]) for v in values)
        grouped.append(Group(key, limit, errors))
    return grouped


def risk(groups, method, later=None, w=Fraction(1)):
    risks = []
    for g in groups:
        loss = g.loss(method, later, w)
        risks.append(loss / g.limit if g.limit else (float("inf") if loss else Fraction(1)))
    return max(risks)


def propose(rows):
    """There is no argument through which to ask for later outcomes."""
    earlier = panel(rows)
    initial = [Group(g.name, g.limit, g.errors[:-1]) for g in earlier]
    memory = FailureMemory(NAMES, initial)
    pairs = memory.search()
    best = choose(pairs)
    half = Fraction(1, 2)
    equal = min(((risk(initial, p.a, p.b, half), p.a, p.b) for p in pairs), default=None)
    proofs = [p.report(NAMES) for p in pairs]
    return {
        "single": min(range(8), key=lambda i: risk(initial, i)),
        "failed": list(memory.rejected),
        "pairs": len(pairs),
        "ruled_out": sum(p.evaluated == 0 for p in pairs),
        "feasible": sum(p.feasible for p in pairs),
        "learned": len(memory.cuts) - memory.initial,
        "pick": [best.a, best.b, str(best.midpoint)] if best else None,
        "equal": [equal[1], equal[2], "1/2"] if equal and equal[0] <= 1 else None,
        "proof_sha256": digest(encode(proofs)),
    }, proofs


def freeze(folder, download):
    frozen = {"methods": NAMES, "files": {}, "decisions": []}
    CACHE.mkdir(parents=True, exist_ok=True)
    for f in FILES["files"]:
        raw = source(f, folder, download)
        data = series(raw)
        market = f["id"]
        frozen["files"][market] = digest(raw)
        for style, left, split, stop in windows():
            choice, proofs = propose(data[left * 24 : split * 24])
            save(CACHE / f"{market}-{style}-{split}.json", proofs)
            frozen["decisions"].append(
                dict(market=market, run=style, start=left, split=split, stop=stop, **choice)
            )
    print("Selections", len(frozen["decisions"]), "SHA-256", save(FROZEN, frozen))


def passes(groups, a, b=None, w=Fraction(1)):
    return all(g.loss(a, b, w) <= g.limit for g in groups)


def outcome(groups, decision):
    individual = [passes(groups, i) for i in range(8)]

    def pair(spec):
        if spec is None:
            return None
        a, b, weight = spec
        works = passes(groups, a, b, Fraction(weight))
        failed = not individual[a] and not individual[b]
        return {"pass": works, "both_failed": failed, "recovered": works and failed}

    def average(g):
        return sum(abs(sum(v)) for v in zip(*g.errors[:8], strict=True)) <= 8 * g.limit

    pick = decision["pick"]
    return {
        "interval": pair(pick),
        "equal": pair(decision["equal"]),
        "same_pair_half": pair([*pick[:2], "1/2"] if pick else None),
        "best_single": individual[decision["single"]],
        "all_eight": all(average(g) for g in groups),
        "dnn": passes(groups, 8),
        "none_individual": not any(individual),
    }


def summarize(cases):
    stats = {"blocks": len(cases)}
    for key in ("interval", "equal", "same_pair_half"):
        available = [c[key] for c in cases if c[key] is not None]
        stats[key] = {
            "attempted": len(available),
            **{
                name: sum(v[name] for v in available)
                for name in ("pass", "both_failed", "recovered")
            },
        }
    for key in ("best_single", "all_eight", "dnn", "none_individual"):
        stats[key] = sum(c[key] for c in cases)
    for i, j in (("interval", "equal"), ("equal", "interval")):
        stats[i + "_only"] = sum(
            bool(c[i] and c[i]["recovered"] and not (c[j] and c[j]["recovered"])) for c in cases
        )
    stats["interval_no_single"] = sum(
        bool(c["none_individual"] and c["interval"] and c["interval"]["pass"]) for c in cases
    )
    return stats


def score(folder):
    pinned = json.loads((ROOT / "docs/partners-lock.json").read_text())
    raw = FROZEN.read_bytes()
    ensure(digest(raw) == pinned["decisions"], "Frozen selections changed.")
    frozen = json.loads(raw)
    ensure(frozen["methods"] == list(NAMES), "Method order changed.")
    report = {}
    for style in ("rolling", "annual"):
        cases = []
        details = {}
        for f in FILES["files"]:
            market = f["id"]
            raw = source(f, folder)
            ensure(digest(raw) == frozen["files"][market], "Source changed after selection.")
            data = series(raw)
            decisions = [
                d for d in frozen["decisions"] if d["run"] == style and d["market"] == market
            ]
            actual = [
                outcome(panel(data[d["split"] * 24 : d["stop"] * 24]), d) for d in decisions
            ]
            details[market] = summarize(actual)
            cases.extend(actual)
        report[style] = {"total": summarize(cases), "markets": details}
        print(style, report[style]["total"])
    print("Results SHA-256", save(REPORT, report))


if __name__ == "__main__":
    os.umask(0o077)
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("stage", choices=("freeze", "score"))
    cmd.add_argument("--folder", type=Path, default=DATA)
    cmd.add_argument("--download", action="store_true")
    args = cmd.parse_args()
    if args.stage == "freeze":
        freeze(args.folder, args.download)
    else:
        score(args.folder)
