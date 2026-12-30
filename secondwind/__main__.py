"""Second Wind local notebook and experiment runner."""

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

from .api import archive
from .experiment import packet_events, seed
from .feeds import Watcher, import_file
from .journal import Journal
from .language import suggestion
from .retry import trial
from .server import serve


def parser():
    p = argparse.ArgumentParser(prog="secondwind", description=__doc__)
    p.add_argument("--db", type=Path, default=Path(".state/notebook.sqlite3"))
    sub = p.add_subparsers(dest="cmd")
    for name in ("serve", "watch", "scan"):
        s = sub.add_parser(name)
        s.add_argument("--inbox", type=Path)
        s.add_argument(
            "--timings",
            type=Path,
            metavar="TARGETS.csv",
            help="Local name map for matching saved light curves. Requires --schedule.",
        )
        s.add_argument(
            "--schedule",
            metavar="EXTRACT_OR_latest",
            help="A local schedule extract, or latest for an explicit public network check. Requires --timings.",
        )
        s.add_argument(
            "--feed",
            action="append",
            default=[],
            help="Opt in to daily or an arXiv category. Repeatable.",
        )
        if name == "serve":
            s.add_argument("--port", type=int, default=8765)
            s.add_argument("--open", action="store_true")
    from .screen import add_commands

    add_commands(sub)
    q = sub.add_parser("partners", help="Find and verify a minimum blend of archived estimates")
    q.add_argument("file", type=Path)
    q.add_argument(
        "--prior", type=Path, help="Replay a receipt on the same rows with optional new columns"
    )
    q.add_argument("--save", type=Path, help="Write a new local proof receipt")
    q.add_argument("--later", type=Path, help="Check the frozen blend on distinct observations")
    q = sub.add_parser("prioritize", help="Rank an archive using original packet measurements")
    q.add_argument("file", type=Path)
    q.add_argument("--objective", choices=("repair", "interaction"), required=True)
    q.add_argument("--slots", type=int, required=True)
    sub.add_parser("recheck", help="Run pending packet and transit checks")
    sub.add_parser(
        "enable", help="Register a built-in representation for local packet retries"
    ).add_argument("method", choices=("positions", "scale"))
    sub.add_parser("examples", help="Seed a new notebook with the example set")
    sub.add_parser("import").add_argument("file", type=Path)
    sub.add_parser("export")
    sub.add_parser("suggest").add_argument("text")
    diff = sub.add_parser(
        "since", help="Show what changed since a notebook record, including late arrivals"
    )
    diff.add_argument("revision", type=int)
    diff.add_argument("--through", type=int)
    diff.add_argument(
        "--earlier", help="Optional source availability date at the earlier revision"
    )
    diff.add_argument("--as-of", help="Optional final source availability date")
    delta = sub.add_parser("changes", help="Compare two evidence dates, including expiry")
    delta.add_argument("earlier")
    delta.add_argument("later")
    for name in ("list", "show", "without", "pairs", "agenda", "brief", "passages"):
        s = sub.add_parser(name)
        if name not in ("list", "pairs", "agenda", "passages"):
            s.add_argument("id")
        s.add_argument("--as-of")
        s.add_argument("--through", type=int)
    s = sub.add_parser("try", help="Try a JSON array or a single column of 128 integers")
    s.add_argument("file", type=Path)
    s.add_argument("--budget", type=int, default=96)
    s.add_argument("--record", metavar="NAME")
    return p


def cli(args):
    p = parser()
    a = p.parse_args(args)
    if not a.cmd:
        a = p.parse_args([*args, "serve"])
    if a.cmd == "screen":
        from .screen import run

        return run(a)
    if a.cmd == "partners":
        from .panels import analyze

        return analyze(a.file, a.prior, a.later, a.save)
    if a.cmd == "prioritize":
        from .allocation import read_rank

        return read_rank(a.file, a.objective, a.slots)
    if a.cmd == "suggest":
        from .discovery import possible_requirements

        return {
            "hypothesis": suggestion(a.text),
            "proposed_targets": possible_requirements(a.text),
        }
    if a.cmd == "try":
        raw = a.file.read_text().strip()
        vals = (
            json.loads(raw)
            if raw.startswith("[")
            else [int(x) for x in raw.replace(",", " ").split()]
        )
        out = trial(vals, a.budget, all_pairs=True)
        if a.record:
            out["receipt"] = Journal(a.db).add(packet_events(vals, a.budget, a.record))
        return out
    if a.cmd in ("serve", "watch", "scan"):
        clock = None
        if a.timings is not None or a.schedule is not None:
            from .schedules import ScheduleReader

            if not (a.timings and a.schedule):
                raise ValueError(
                    "Supply both --timings TARGETS.csv and --schedule EXTRACT_OR_latest."
                )
            clock = ScheduleReader(a.timings, a.schedule)
        inbox = a.inbox or a.db.parent / "inbox"
        if a.cmd == "serve":
            return serve(a.db, a.port, inbox, a.feed, a.open, clock)
        watcher = Watcher(Journal(a.db), inbox, a.feed, clock)
        if a.cmd == "scan":
            changes = watcher.scan(force=True)
            if watcher.errors:
                raise ValueError(json.dumps({"committed": changes, "errors": watcher.errors}))
            if clock is not None:
                return {"schedule": clock.status, "committed": changes}
            return changes
        previous = {}
        while True:
            for result in watcher.scan():
                print(json.dumps(result, ensure_ascii=False), flush=True)
            if previous != watcher.errors:
                previous = dict(watcher.errors)
                print(json.dumps({"errors": previous}), file=sys.stderr, flush=True)
            time.sleep(2)
    book = Journal(a.db)
    if a.cmd in ("enable", "recheck"):
        from .recheck import capability, recheck

        receipts = []
        if a.cmd == "enable":
            e = capability(a.method)
            prior = next((r for r in book.all() if r["id"] == e["id"]), None)
            if prior is not None and prior != capability(a.method, prior["date"]):
                raise ValueError("The method identifier already has different content.")
            if prior is None:
                receipts.append(book.add(e))
        while True:
            result = recheck(book)
            if not result or not result["added"]:
                break
            receipts.append(result)
        return receipts
    if a.cmd == "since":
        return book.since(a.revision, through=a.through, as_of=a.as_of, earlier=a.earlier)
    if a.cmd == "changes":
        return book.between(a.earlier, a.later)
    if a.cmd == "examples":
        return {"revision": seed(book).revision()}
    if a.cmd == "import":
        return import_file(book, a.file)
    if a.cmd == "export":
        return archive(book.all())
    cut = dict(through=a.through, as_of=a.as_of)
    if a.cmd == "passages":
        from .reading import passages

        return passages(book.all(a.through), a.as_of)
    if a.cmd == "agenda":
        from .agenda import exercise

        return exercise(book.all(a.through), a.as_of)
    if a.cmd == "without":
        return book.preview(a.id, **cut)["changes"]
    snapshot = book.snapshot(**cut)
    if a.cmd == "brief":
        from .brief import render

        return render(snapshot, a.id)
    if a.cmd == "pairs":
        return snapshot["combinations"]
    decisions = snapshot["ideas"]
    if a.cmd == "show":
        for d in decisions:
            if d["idea"]["id"] == a.id:
                return d
        raise ValueError("No active project with that ID at this time.")
    return [
        dict(
            id=r["idea"]["id"],
            title=r["idea"]["title"],
            status=r["status"],
            plans=r["plan_count"],
            leads=len(r["leads"]),
        )
        for r in decisions
    ]


def main():
    os.umask(0o077)
    try:
        result = cli(sys.argv[1:])
        if isinstance(result, str):
            print(result, end="")
        elif result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except KeyboardInterrupt:
        pass
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        sqlite3.Error,
        OverflowError,
        RecursionError,
    ) as exc:
        print("Second Wind could not finish.", exc, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
