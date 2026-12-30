"""Text-only ingestion. Imported articles may suggest a connection, never pass a gate."""

import html
import re
import time
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from .importers import lab_table, notebook_markdown, ris
from .journal import fingerprint
from .recheck import recheck
from .schema import check, day, loads

MAX_FILE = 8_000_000
DAILY = "https://raw.githubusercontent.com/AtharvaDomale/Daily-HuggingFace-AI-Papers/main/data/latest.json"
EXTENSIONS = {
    ".json",
    ".jsonl",
    ".ndjson",
    ".atom",
    ".rss",
    ".xml",
    ".md",
    ".txt",
    ".csv",
    ".ris",
    ".pdf",
}


def clean(s):
    return " ".join(html.unescape(re.sub(r"<[^>]{1,150}>", " ", str(s or ""))).split())


def dated(s):
    if not s:
        return date.today().isoformat()
    try:
        return day(s.strip()[:10])
    except ValueError:
        return parsedate_to_datetime(s).date().isoformat()


def lead(title, text, source, field, when=None):
    title = clean(title)[:400].strip()
    obj = dict(
        type="evidence",
        grade="lead",
        title=title,
        field=clean(field)[:100].strip() or "Literature",
        text=(clean(text) or title)[:16000].strip(),
        source=clean(source)[:4096].strip(),
    )
    obj["id"] = "feed." + fingerprint(obj)[:32]
    obj["date"] = dated(when)
    return obj


def papers_xml(raw, field="Literature"):
    check(not re.search(r"<!DOCTYPE|<!ENTITY", raw, re.I), "Only simple XML feeds are accepted.")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("Invalid XML feed.") from exc
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    check(root.tag in ("rss", "feed", "RDF"), "Expected RSS or Atom.")
    rows = []
    for node in root.iter():
        if node.tag not in ("item", "entry"):
            continue

        def get(*tags):
            for tag in tags:
                elem = node.find(tag)
                if elem is not None:
                    value = (
                        "".join(elem.itertext()).strip() or elem.get("href") or elem.get("term")
                    )
                    if value:
                        return value
            return None

        links = [
            e.get("href")
            for e in node.findall("link")
            if e.get("rel", "alternate") == "alternate"
        ]
        url = next((u for u in links if u), None) or get("link", "id", "guid")
        rows.append(
            lead(
                get("title"),
                get("summary", "description", "content"),
                url,
                get("category") or field,
                get("updated", "pubDate", "published", "date"),
            )
        )
    return rows


def papers_daily(raw):
    rows = loads(raw)
    check(isinstance(rows, list), "Expected a list of paper entries.")
    result = []
    for row in rows:
        check(
            isinstance(row, dict) and isinstance(row.get("details"), dict),
            "Unknown daily feed format.",
        )
        result.append(
            lead(
                row.get("title"),
                row["details"].get("abstract"),
                row.get("paper_url"),
                "Machine learning",
                row.get("scraped_date"),
            )
        )
    return result


def parse_file(path, raw):
    ext = path.suffix.lower()
    if path.name.lower().endswith(".wind.md"):
        return notebook_markdown(raw)
    if path.name.lower().endswith(".trials.csv"):
        from .contrasts import from_table

        return from_table(raw)
    if ext == ".csv":
        return lab_table(raw)
    if ext == ".ris":
        return ris(raw, lead)
    if ext in (".rss", ".atom", ".xml"):
        return papers_xml(raw)
    if ext in (".txt", ".md"):
        lines = raw.strip().splitlines()
        check(lines, "Empty note.")
        title = lines[0].lstrip("# ").strip()
        return [lead(title, " ".join(lines[1:]) or title, path.name, "Field notes")]
    if ext in (".ndjson", ".jsonl"):
        return [loads(line) for line in raw.splitlines() if line.strip()]
    for kind in ("light", "orbit"):
        if path.name.lower().endswith("." + kind + ".json"):
            from .transits import read_source

            return [read_source(loads(raw), kind)]
    if ext == ".json":
        obj = loads(raw)
        if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "paper_url" in obj[0]:
            return papers_daily(raw)
        if isinstance(obj, dict) and obj.get("format") == "second-wind/1":
            check(
                fingerprint(obj["events"]) == obj.get("digest"),
                "Archive content differs from digest.",
            )
            return obj["events"]
        return obj if isinstance(obj, list) else [obj]
    raise ValueError("Use JSON, JSONL, Markdown, CSV, RIS, RSS or Atom.")


def import_file(book, path):
    path = Path(path)
    check(path.is_file() and not path.is_symlink(), "Read a regular file.")
    with path.open("rb") as f:
        raw = f.read(MAX_FILE + 1)
    check(len(raw) <= MAX_FILE, "Use files no larger than 8 MB.")
    if path.suffix.lower() == ".pdf":
        from .papers import import_pdf

        return import_pdf(book, path.name, raw)
    if path.name.lower().endswith((".screen.csv", ".readings.csv", ".later.csv")):
        from .screen_watch import record

        return record(book, path.name, raw.decode("utf-8-sig"))
    if path.name.lower().endswith(".partners.csv"):
        from .panels import record

        return record(book, path.name, raw.decode("utf-8-sig"))
    return book.add(parse_file(path, raw.decode("utf-8-sig")), imported=True)


def fetch(category):
    if category == "daily":
        url = DAILY
    else:
        check(re.fullmatch(r"[A-Za-z][A-Za-z.-]{0,47}", category), "Invalid arXiv subject.")
        url = "https://rss.arxiv.org/atom/" + category
    request = Request(url, headers={"User-Agent": "SecondWind/0.1 (local literature reader)"})
    with urlopen(request, timeout=30) as response:
        data = response.read(MAX_FILE + 1)
    check(len(data) <= MAX_FILE, "Provider response exceeds 8 MB.")
    raw = data.decode("utf-8-sig")
    return papers_daily(raw) if category == "daily" else papers_xml(raw, category)


class Watcher:
    def __init__(self, book, folder=None, feeds=(), timings=None):
        self.book, self.folder, self.feeds = book, Path(folder) if folder else None, feeds
        self.seen = {}
        self.due = {}
        self.errors = {}
        self.timings = timings
        self.rechecked_at = None
        self.day = date.today().isoformat()

    def scan(self, force=False):
        receipts = []
        today = date.today().isoformat()
        if self.day < today:
            delta = self.book.between(self.day, today)
            if delta:
                receipts.append(
                    dict(revision=self.book.revision(), added=[], changes=delta, effective=today)
                )
            self.day = today
        if self.folder:
            self.folder.mkdir(exist_ok=True, parents=True)
            paths = [
                p
                for p in sorted(
                    self.folder.iterdir(),
                    key=lambda item: (item.name.lower().endswith(".later.csv"),
                                      item.name.lower().endswith(".readings.csv"),item.name),
                )
                if not p.name.startswith(".")
                and p.suffix.lower() in EXTENSIONS
                and not p.is_symlink()
                and p.is_file()
            ]
            current = {p.name for p in paths}
            for key in list(self.seen):
                if key not in current:
                    self.seen.pop(key)
                    self.errors.pop(key, None)
            for p in paths:
                try:
                    info = p.stat()
                    stamp = (info.st_ino, info.st_mtime_ns, info.st_size)
                    old = self.seen.get(p.name)
                    if not force and old != stamp:
                        self.seen[p.name] = stamp
                        continue
                    if (
                        not force
                        and old == stamp
                        and ("read", p.name) in self.due
                        and self.due["read", p.name] == stamp
                    ):
                        continue
                    receipt = import_file(self.book, p)
                    self.seen[p.name] = stamp
                    self.due["read", p.name] = stamp
                    self.errors.pop(p.name, None)
                    if receipt["added"]:
                        receipts.append(receipt)
                except (
                    ValueError,
                    OSError,
                    KeyError,
                    TypeError,
                    OverflowError,
                    RecursionError,
                ) as exc:
                    self.errors[p.name] = str(exc)
        for category in self.feeds:
            if not force and time.monotonic() < self.due.get(category, 0):
                continue
            try:
                receipt = self.book.add(fetch(category), imported=True)
                self.errors.pop(category, None)
                if receipt["added"]:
                    receipts.append(receipt)
            except (
                ValueError,
                OSError,
                KeyError,
                TypeError,
                OverflowError,
                RecursionError,
            ) as exc:
                self.errors[category] = str(exc)
            self.due[category] = time.monotonic() + 21600
        if self.timings is not None:
            try:
                updated = self.timings.scan(self.book, force)
                if updated and updated["added"]:
                    receipts.append(updated)
                if self.timings.status is not None:
                    self.errors.pop("timing schedule", None)
            except (
                ValueError,
                OSError,
                KeyError,
                TypeError,
                OverflowError,
                RecursionError,
            ) as exc:
                self.errors["timing schedule"] = str(exc)
                # An unavailable source must not silently reuse an old snapshot as a fresh answer.
                self.timings.cache = None
                self.timings.status = None
                self.timings.stamp = None
        stamp = (self.book.revision(), date.today().isoformat())
        if force or stamp != self.rechecked_at:
            result = recheck(self.book)
            if result and result["added"]:
                receipts.append(result)
            else:
                self.rechecked_at = stamp
        return receipts
