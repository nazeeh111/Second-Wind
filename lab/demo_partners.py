"""Run a local arrival from a failed archive through a later measurement.

The default rows are a constructed sensor example. Pass --folder to run the
same product path on the French archive after preparing the pinned CSVs.
"""

import argparse
import json
import os
from pathlib import Path

from secondwind.feeds import Watcher
from secondwind.journal import Journal, fingerprint
from secondwind.panels import analyze, parse

from .partner_study import FILES, ROOT, series, source

TABLE = "calibration.partners.csv"


def sensor():
    """No three corners can reproduce the center within this tolerance."""
    start = ["id,group,observed,budget,Optical,Thermal,Acoustic"]
    arrival = [start[0] + ",Inertial"]
    later = [arrival[0]]
    for index, condition in enumerate(("Cold", "Humid", "Windy")):
        for t in range(3):

            def line(when, y, axis=index, regime=condition, step=t):
                fields = [
                    when + str(axis * 3 + step),
                    regime,
                    y,
                    0.1,
                    *(y + 2 * (k == axis) for k in range(3)),
                ]
                return ",".join(map(str, fields))

            y = 10 + index * 20 + t
            row = line("r", y)
            start.append(row)
            arrival.append(row + "," + str(y - 1))
            later.append(line("s", y + 5) + "," + str(y + 4))
    return ["\n".join(rows) + "\n" for rows in (start, arrival, later)]


def archived(folder):
    spec = next(f for f in FILES["files"] if f["id"] == "FR")
    rows = series(source(spec, folder))

    def show(value):
        sign = "-" if value < 0 else ""
        a, b = divmod(abs(value), 1000000)
        return f"{sign}{a}.{b:06d}"

    def build(start, n):
        cols = (0, 10, 1, 2, 3, 4, 6)[: 2 + n]
        out = [
            "id,group,observed,reference,DNN 1,DNN 2,DNN 3,DNN 4" + (",LEAR 56" if n == 5 else "")
        ]
        for k in range(24 * start, 24 * (start + 28)):
            block = "first" if k % 24 < 12 else "last"
            out.append(f"hour{k},{block}," + ",".join(show(rows[k][j]) for j in cols))
        return "\n".join(out) + "\n"

    return [build(308, 4), build(308, 5), build(336, 5)]


def run(raw, where):
    # Keep previous files intact. The caller gets a reproducible, self-contained
    # exercise with an actual journal, so it can be reopened in the notebook.
    if where.is_symlink():
        raise ValueError("Choose a regular demo directory.")
    where.mkdir(parents=True, exist_ok=True)
    files = [where / k / TABLE for k in ("before", "arrival", "later")]
    marker = where / ".second-wind-demo"
    contents = fingerprint(raw)
    if any(where.iterdir()):
        if marker.is_symlink() or not marker.is_file() or marker.read_text() != contents:
            raise ValueError("Use an empty demo directory or a matching previous demo.")
    else:
        with marker.open("x") as stream:
            stream.write(contents)
    if (where / "notebook.sqlite3").is_symlink():
        raise ValueError("Choose a regular demo journal.")
    for path in files:
        if path.parent.is_symlink() or (
            path.parent.exists()
            and any(entry != path or entry.is_symlink() for entry in path.parent.iterdir())
        ):
            raise ValueError("Unexpected file in the demo inbox. Choose a fresh --out directory.")
    for text, f in zip(raw, files, strict=True):
        f.parent.mkdir(exist_ok=True)
        if f.exists():
            if f.is_symlink() or f.read_text() != text:
                raise ValueError("Existing demo files differ. Choose another --out directory.")
        else:
            with f.open("x", newline="") as out:
                out.write(text)
    db = Journal(where / "notebook.sqlite3")
    if db.revision() not in (0, 3, 5):
        raise ValueError("Choose a fresh --out directory for the demo.")
    expected = "mix." + fingerprint(["calibration", parse(raw[0]).frame])[:28]
    if any(
        item["id"] != expected and not item["id"].startswith(expected + ".") for item in db.all()
    ):
        raise ValueError("This is not a demo journal.")
    before = where / "before.proof.json"
    later = where / "arrival.proof.json"
    results = []
    for i, path in enumerate(files[:2]):
        saved = (before, later)[i]
        if saved.exists():
            replay = analyze(path, saved)
            if replay["update"]["state"] != "replayed":
                raise ValueError("Demo receipt refers to another panel.")
        diagnostic = analyze(
            path,
            before if i else None,
            files[2] if i else None,
            None if saved.exists() else saved,
        )
        watcher = Watcher(db, path.parent)
        watcher.scan(force=True)
        if watcher.errors:
            raise ValueError(str(watcher.errors))
        if watcher.scan(force=True) or watcher.errors:
            raise ValueError("Repeated import was not idempotent.")
        results.append(diagnostic)
    first, updated = results

    def status(n):
        return db.snapshot(through=n)["ideas"][0]["status"]

    if not (
        len(db.all()) == 5
        and status(3) == "failed"
        and status(5) == "passed"
        and first["status"] == "blocked"
        and updated.get("minimum") == 4
    ):
        raise ValueError("Unexpected history. Choose a new demo directory.")
    return {
        "journal": str(db.path),
        "before": status(3),
        "after": status(5),
        "old_proof_requires": updated["update"]["minimum"],
        "minimum": updated["minimum"],
        "mixture": updated["mixture"],
        "next_rows": updated["later"],
    }


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--folder", type=Path, help="Use the French benchmark CSV instead of synthetic data"
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    raw = archived(args.folder) if args.folder else sensor()
    out = args.out or ROOT / ".work" / ("france-demo" if args.folder else "sensor-demo")
    print(json.dumps(run(raw, out), indent=2))
