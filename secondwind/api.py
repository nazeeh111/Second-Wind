"""One interface for desktop, loopback and archived snapshots."""

import base64
import json
from datetime import date
from html import escape
from pathlib import Path
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

from .discovery import Finder, possible_requirements
from .experiment import examples, packet_events, seed
from .feeds import MAX_FILE, Watcher, parse_file
from .journal import Journal, canonical, fingerprint
from .language import suggestion
from .planner import Index, active_at
from .recheck import METHODS, capability, eligible
from .retry import WEIGHTS, trial
from .schema import check
from .transfer import examine

STATIC = Path(__file__).parent / "static"
DATA = WEIGHTS.parent
CONTENTS = {
    "/": "index.html",
    "/style.css": "style.css",
    "/app.js": "app.js",
    "/next.css": "next.css",
    "/early.js": "early.js",
    "/columns.js": "columns.js",
    "/verify.js": "verify.js",
    "/next.js": "next.js",
    "/policy.js": "policy.js",
    "/sky.js": "sky.js",
    "/partners.js": "partners.js",
    "/OFL.txt": "OFL.txt",
    "/Geist.ttf": "Geist.ttf",
    "/mark.svg": "mark.svg",
    "/favicon.ico": "mark.svg",
}


def archive(events):
    return dict(format="second-wind/1", digest=fingerprint(events), events=events)


def laboratory():
    data = {
        "examples": examples(),
        "priorities": json.loads((WEIGHTS / "priorities.json").read_text()),
    }
    for k in (
        "summary",
        "followup",
        "recovery",
        "allocation",
        "sky",
        "chronology",
        "four",
    ):
        if (DATA / (k + ".json")).is_file():
            data[k] = json.loads((DATA / (k + ".json")).read_text())
    return data


def html_file(embedded=None):
    """Single file, no CDN. Only embed examples or an explicitly selected archive."""

    def uri(f, mime):
        payload = base64.b64encode((STATIC / f).read_bytes()).decode()
        return "data:" + mime + ";base64," + payload

    doc = (STATIC / "index.html").read_text()
    for name in ("style.css", "next.css"):
        css = (
            (STATIC / name)
            .read_text()
            .replace("Geist.ttf", uri("Geist.ttf", "font/ttf"))
        )
        doc = doc.replace(
            f'<link rel="stylesheet" href="/{name}">', "<style>" + css + "</style>"
        )
    doc = doc.replace("/mark.svg", uri("mark.svg", "image/svg+xml"))
    # Carry the full license with the embedded font, including in a detached reader.
    license_text = escape((STATIC / "OFL.txt").read_text())
    doc = doc.replace(
        "</body>", '<template id="fontLicense">' + license_text + "</template></body>"
    )
    # No user-controlled strings are inserted into script tags without JSON escaping.
    init = (
        ""
        if embedded is None
        else "window.EDITION=" + canonical(embedded).replace("<", "\\u003c") + ";\n"
    )
    scripts = (
        "policy.js",
        "sky.js",
        "partners.js",
        "early.js",
        "columns.js",
        "verify.js",
        "next.js",
        "app.js",
    )
    for name in scripts:
        doc = doc.replace(f'<script src="/{name}" defer></script>', "")
    code = chr(10).join((STATIC / name).read_text() for name in scripts)
    return doc.replace("</body>", "<script>" + init + code + "</script>\n</body>")


def watch_loop(watcher, stop):
    import sys

    while not stop.is_set():
        try:
            for receipt in watcher.scan():
                print(
                    canonical(
                        {"revision": receipt["revision"], "changes": receipt["changes"]}
                    ),
                    file=sys.stderr,
                    flush=True,
                )
            watcher.errors.pop("reader", None)
        except Exception as exc:
            watcher.errors["reader"] = str(exc)
        stop.wait(2)


class Workspace:
    def __init__(self, path, folder=None, feeds=(), timings=None):
        path = Path(path)
        check(
            path.name != "examples-v1.sqlite3",
            "Choose a separate name for your private notebook.",
        )
        self.book = Journal(path)
        self.demo = seed(Journal(path.parent / "examples-v1.sqlite3"))
        self.reader = Watcher(self.book, folder, feeds, timings)
        self.stop = Event()
        self.thread = None

    def start(self):
        self.thread = Thread(
            target=watch_loop, args=(self.reader, self.stop), daemon=True
        )
        self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=2)

    def call(self, url, obj=None):
        path = urlsplit(url)
        args = {k: v[-1] for k, v in parse_qs(path.query).items()}
        space = args.get("space", "private")
        check(space in ("private", "examples"), "Unknown notebook.")
        book = self.demo if space == "examples" else self.book
        endpoint = path.path
        if obj is not None:
            check(isinstance(obj, dict), "Expected a JSON object.")
            if endpoint == "/api/screen-id":
                from .partial import read_panel

                check(
                    set(obj) == {"table", "history"} and type(obj["history"]) is bool,
                    "Supply a local panel and a digest mode.",
                )
                return read_panel(obj["table"]).identity(history=obj["history"])
            if endpoint == "/api/partners":
                from .panels import fit, holdout, parse

                table = parse(obj["text"])
                report, memo = fit(table)
                if "later" in obj:
                    check(memo, "The earlier selection has no verified mixture.")
                    report["later"] = holdout(table, memo, parse(obj["later"]))
                return report
            if endpoint == "/api/trial":
                test = trial(obj["words"], obj["budget"], all_pairs=True)
                if obj.get("followup"):
                    test["followup"] = examine(obj["words"], obj["budget"])
                return test
            if endpoint == "/api/suggest":
                check(
                    isinstance(obj["text"], str) and len(obj["text"]) <= 10000,
                    "Use a shorter note.",
                )
                events = book.all()
                idx = Index(active_at(events))
                query = {
                    "id": "draft/only",
                    "title": "",
                    "type": "idea",
                    "field": "",
                    "observation": obj["text"],
                }
                idx.by_id[query["id"]] = query
                from .journal import inspect

                links = Finder(idx).learn(inspect(events)).find(query, 3)
                return {
                    "result": suggestion(obj["text"]),
                    "matches": links["leads"],
                    "analogies": links["analogies"] + links["experience"],
                    "needs": possible_requirements(obj["text"]),
                }
            expected = obj["revision"]
            check(type(expected) is int, "A current revision is required.")
            if endpoint == "/api/enable":
                key = obj.get("key")
                check(
                    isinstance(key, str) and key in METHODS, "Select a built-in method."
                )
                prior = next(
                    (e for e in book.all() if e["id"] == capability(key)["id"]), None
                )
                check(
                    not prior,
                    "Method already registered. Inspect its source or reverse its withdrawal.",
                )
                queued = book.add(capability(key), expected, after_checks=True)
                return queued
            if endpoint == "/api/append":
                return book.add(obj["events"], expected)
            if endpoint == "/api/import":
                if "pdf" in obj:
                    from .papers import decode_pdf, import_pdf

                    check(
                        set(obj) == {"revision", "file", "pdf"}
                        and isinstance(obj["file"], str)
                        and obj["file"].lower().endswith(".pdf"),
                        "Use a named PDF.",
                    )
                    return import_pdf(
                        book, Path(obj["file"]).name, decode_pdf(obj["pdf"]), expected
                    )
                check(
                    isinstance(obj["file"], str)
                    and isinstance(obj["text"], str)
                    and len(obj["text"].encode()) <= MAX_FILE,
                    "Import a file of at most 8 MB.",
                )
                if obj["file"].lower().endswith((".screen.csv", ".readings.csv", ".later.csv")):
                    from .screen_watch import record

                    check(space == "private", "Save a screening table in My research.")
                    return record(book, obj["file"], obj["text"], expected)
                if obj["file"].lower().endswith(".partners.csv"):
                    from .panels import record

                    check(space == "private", "Record estimates in My research.")
                    return record(book, obj["file"], obj["text"], expected)
                data = parse_file(Path(Path(obj["file"]).name), obj["text"])
                return book.add(data, expected, imported=True)
            if endpoint == "/api/archive-trial":
                rows = packet_events(obj["words"], obj["budget"], obj["name"])
                return dict(book.add(rows, expected), idea=rows[0]["id"])
        else:
            health = dict(
                revision=book.revision(),
                today=date.today().isoformat(),
                errors=dict(self.reader.errors) if space == "private" else {},
                inbox=str(self.reader.folder)
                if self.reader.folder and space == "private"
                else None,
                feeds=(
                    list(self.reader.feeds)
                    + (["Transit schedule"] if self.reader.timings else [])
                )
                if space == "private"
                else [],
                timings=self.reader.timings.status
                if space == "private" and self.reader.timings
                else None,
            )
            if endpoint == "/api/status":
                return health
            cut = dict(
                through=int(args["through"]) if "through" in args else None,
                as_of=args.get("as_of"),
            )
            if endpoint == "/api/since":
                return book.since(
                    int(args["revision"]), earlier=args.get("earlier"), **cut
                )
            if endpoint == "/api/passages":
                from .reading import passages

                return passages(book.all(cut["through"]), cut["as_of"])
            if endpoint == "/api/brief":
                from .brief import render

                return render(book.snapshot(**cut), args["id"])
            if endpoint == "/api/agenda":
                from .agenda import exercise

                return exercise(book.all(cut["through"]), cut["as_of"])
            if endpoint == "/api/state":
                state = book.snapshot(**cut)
                _, enabled = eligible(
                    [h["record"] for h in state["history"]], state["as_of"]
                )
                registered = {h["record"]["id"] for h in state["history"]}
                available = [
                    dict(
                        key=k,
                        title=v[0],
                        active=v[1] in enabled,
                        registered=capability(k)["id"] in registered,
                        id=capability(k)["id"],
                    )
                    for k, v in METHODS.items()
                ]
                return dict(state, health=health, methods=available)
            if endpoint == "/api/without":
                return book.preview(args["id"], **cut)
            if endpoint == "/api/download":
                return archive(book.all())
            if endpoint == "/api/examples":
                return laboratory()
        raise LookupError("Unknown endpoint.")
