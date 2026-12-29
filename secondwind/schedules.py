"""Watch a specific ExoClock-derived planning feed. All target matching is local."""

import csv
import io
import re
import time
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha1, sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .journal import fingerprint
from .planner import Index, active_at
from .schema import check, day, loads, string, validate
from .transits import read_source

REPO = "fran-zuch/ttv-prioritisation"
INDEX = "https://api.github.com/repos/" + REPO + "/git/trees/HEAD?recursive=1"
ROOT = "https://raw.githubusercontent.com/" + REPO + "/"
PATTERN = re.compile(r"output/outputs_(\d{8})\.csv")
SCHEDULE_LIMIT = 48_000_000
FIELDS = ("name", "T0", "P", "duration_hours", "ttv_flag")
FORMAT = "second-wind/timing-extract/1"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "Unexpected schedule redirect", headers, fp)


def download(url, limit):
    req = Request(url, headers={"User-Agent": "SecondWind/0.1 transit reanalysis"})
    with build_opener(NoRedirect).open(req, timeout=30) as response:
        check(response.status == 200, "Unexpected response from the timing archive.")
        raw = response.read(limit + 1)
    check(0 < len(raw) <= limit, "Schedule response missing or exceeds its size limit.")
    return raw


def read_small(path):
    path = Path(path)
    check(path.is_file() and not path.is_symlink(), "Choose a regular file.")
    with path.open("rb") as stream:
        content = stream.read(512001)
    check(len(content) <= 512000, "Use a compact timing file of at most 512 KB.")
    return content.decode("utf-8-sig")


def table(text, required, max_count):
    try:
        parser = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        header = parser.fieldnames
        check(
            header and len(header) == len(set(header)) and set(required) <= set(header),
            "Invalid or missing catalog columns.",
        )
        for i, row in enumerate(parser):
            check(
                i < max_count and None not in row and None not in row.values(),
                "Unexpected, truncated or oversized timing table.",
            )
            yield row
    except csv.Error as exc:
        raise ValueError("Could not read the timing CSV.") from exc


def mappings(path):
    """Each external identifier must have exactly one reviewed local interpretation."""
    fields = ("name", "target", "planet")
    result = {}
    for row in table(read_small(path), fields, 256):
        check(set(row) == set(fields), "Use name, target and planet as the only map columns.")
        for k, v in row.items():
            string(v, k, 100)
            check(v.isprintable(), "Mapping contains control characters.")
        name, target, planet = (row[k] for k in fields)
        check(
            name == planet.replace(" ", "") and name not in result,
            "Use one exact planet name per row. Only spacing may differ.",
        )
        result[name] = (target, planet)
    check(result, "No planet bindings.")
    return result


def canonical_path(when):
    return "output/outputs_" + day(when).replace("-", "") + ".csv"


def latest_entry(tree, today):
    check(
        type(tree) is dict
        and tree.get("truncated") is False
        and isinstance(tree.get("tree"), list),
        "Partial schedule index.",
    )
    commit = tree.get("sha")
    check(
        isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit),
        "Invalid catalog revision.",
    )
    found = {}
    for node in tree["tree"]:
        check(
            isinstance(node, dict) and isinstance(node.get("path"), str), "Invalid schedule entry."
        )
        match = PATTERN.fullmatch(node["path"])
        if not match:
            continue
        when = date.fromisoformat(match.group(1)).isoformat()
        if when > day(today):
            continue
        check(
            when not in found
            and node.get("mode") == "100644"
            and node.get("type") == "blob"
            and type(node.get("size")) is int
            and 0 < node["size"] <= SCHEDULE_LIMIT
            and isinstance(node.get("sha"), str)
            and re.fullmatch("[0-9a-f]{40}", node["sha"]),
            "Ambiguous or invalid schedule entry.",
        )
        found[when] = node
    check(found, "No dated schedule available.")
    when = max(found)
    return commit, when, found[when]


def raw_schedule(tree, today, fetch=download):
    revision, when, item = latest_entry(tree, today)
    url = ROOT + revision + "/" + canonical_path(when)
    data = fetch(url, item["size"])
    check(len(data) == item["size"], "Incomplete schedule.")
    prefix = f"blob {len(data)}\0".encode()
    check(
        sha1(prefix + data, usedforsecurity=False).hexdigest() == item["sha"],
        "The schedule does not match its Git index entry.",
    )
    return revision, when, data


def extract(data, revision, when, bindings):
    """Retain only numeric timing facts and row counts for the locally bound planets."""
    selected = {}
    total = 0
    for row in table(data.decode("utf-8-sig"), FIELDS, 25000):
        total += 1
        key = row["name"]
        if key not in bindings:
            continue
        params = {k: row[k] for k in FIELDS[1:]}
        item = selected.setdefault(key, dict(values=params, rows=0))
        check(params == item["values"], "Conflicting schedule rows for " + key + ".")
        item["rows"] += 1
    check(total > 0, "Empty schedule.")
    body = dict(
        format=FORMAT,
        revision=revision,
        date=day(when),
        sha256=sha256(data).hexdigest(),
        rows=total,
        clocks=selected,
    )
    result = dict(body, digest=fingerprint(body))
    validate_extract(result)
    return result


def validate_extract(obj):
    fields = {"format", "revision", "date", "sha256", "rows", "clocks", "digest"}
    check(
        type(obj) is dict and set(obj) == fields and obj["format"] == FORMAT,
        "Unexpected timing extract.",
    )
    check(
        fingerprint({k: v for k, v in obj.items() if k != "digest"}) == obj["digest"],
        "Timing extract differs from its saved digest.",
    )
    day(obj["date"])
    for k, n in (("revision", 40), ("sha256", 64)):
        check(
            isinstance(obj[k], str) and re.fullmatch("[0-9a-f]{" + str(n) + "}", obj[k]),
            "Missing schedule provenance.",
        )
    check(
        type(obj["rows"]) is int
        and 0 < obj["rows"] <= 25000
        and isinstance(obj["clocks"], dict)
        and len(obj["clocks"]) <= 256,
        "Invalid catalog counts.",
    )
    count = 0
    for key, row in obj["clocks"].items():
        string(key, "catalog name", 100)
        check(
            isinstance(row, dict)
            and set(row) == {"values", "rows"}
            and type(row["rows"]) is int
            and row["rows"] > 0
            and isinstance(row["values"], dict)
            and set(row["values"]) == set(FIELDS[1:]),
            "Bad timing record.",
        )
        count += row["rows"]
        for k, v in row["values"].items():
            check(
                isinstance(v, str) and re.fullmatch(r"\d{1,8}(?:\.\d{1,12})?", v),
                "Non-decimal value for " + k + ".",
            )
        check(row["values"]["ttv_flag"] in ("0", "1"), "Invalid timing flag.")
    check(count <= obj["rows"], "Schedule counts disagree.")
    return obj


def solution(archive, name, mapping):
    target, planet = mapping
    vals = archive["clocks"][name]["values"]
    check(vals["ttv_flag"] == "0", "Flagged timing variation. Review the orbit by hand.")
    epoch, period, hours = (Decimal(vals[k]) for k in ("T0", "P", "duration_hours"))
    check(
        all(n == n.quantize(Decimal("1e-9")) for n in (epoch, period)),
        "This timing needs finer precision. Review the original source.",
    )
    duration = (hours / 24).quantize(Decimal("1e-9"))
    check(
        all(Decimal(str(float(n))) == n for n in (epoch, period, duration)),
        "Unsupported decimal precision.",
    )
    orbit = dict(target=target, epoch=float(epoch), period=float(period), duration=float(duration))
    # The solution, not the schedule date, identifies the experiment.
    key = "schedule." + fingerprint([name, planet, orbit])[:32]
    original = ROOT + archive["revision"] + "/" + canonical_path(archive["date"])
    record = read_source(
        dict(
            **orbit,
            id=key,
            planet=planet,
            title="Scheduling prediction for " + planet,
            date=archive["date"],
            source=original,
        ),
        "orbit",
    )
    record["text"] += (
        f" ExoClock-derived schedule. Source duration {vals['duration_hours']} hours."
        f" {archive['clocks'][name]['rows']} schedule entries agreed."
        " Treat the exported time as BJD for screening only. Confirm time standards and drift separately."
        f" Schedule SHA-256 {archive['sha256']}."
    )
    return validate(record)


def proposals(events, bindings, archive, today):
    validate_extract(archive)
    check(archive["date"] <= day(today), "The schedule is dated in the future.")
    active = Index(active_at(events, today))
    targets = {
        event["photometry"]["target"]
        for event in active.by_id.values()
        if "photometry" in event and event["id"] not in active.challenges
    }
    previous = {e["id"]: e for e in events}
    pending = []
    stats = dict(
        date=archive["date"],
        sha256=archive["sha256"],
        matched=0,
        absent=[],
        flagged=[],
        unchanged=0,
    )
    for name, binding in bindings.items():
        if binding[0] not in targets:
            continue
        if name not in archive["clocks"]:
            stats["absent"].append(name)
            continue
        if archive["clocks"][name]["values"]["ttv_flag"] != "0":
            stats["flagged"].append(name)
            continue
        result = solution(archive, name, binding)
        stats["matched"] += 1
        existing = previous.get(result["id"])
        if existing is not None:
            check(
                existing.get("orbit") == result["orbit"]
                and existing.get("planet") == result["planet"],
                "An earlier record conflicts with this timing ID.",
            )
            stats["unchanged"] += 1
        else:
            pending.append(result)
    return pending, stats


@dataclass
class ScheduleReader:
    """Optional public source. No notebook value is interpolated in a network request."""

    map_file: Path
    schedule: str
    due: float = 0
    cache: dict | None = None
    stamp: tuple | None = None
    status: dict | None = None
    last_seen: tuple | None = None

    def __post_init__(self):
        self.bindings = mappings(self.map_file)

    def scan(self, book, force=False):
        today = date.today().isoformat()
        now = time.monotonic()
        revision = book.revision()
        stamp = None
        if self.schedule == "latest":
            refresh = force or now >= self.due
        else:
            info = Path(self.schedule).stat()
            stamp = (info.st_ino, info.st_mtime_ns, info.st_size)
            refresh = force or stamp != self.stamp
        if refresh:
            if self.schedule == "latest":
                self.due = now + 21600
                tree = loads(download(INDEX, 2_000_000).decode("utf-8"))
                rev, when, entry = latest_entry(tree, today)
                key = (entry["sha"], when)
                if self.cache is None or self.stamp != key:
                    rev, when, raw = raw_schedule(tree, today, download)
                    self.cache = extract(raw, rev, when, self.bindings)
                    self.stamp = key
            else:
                self.cache = validate_extract(loads(read_small(self.schedule)))
                self.stamp = stamp
            self.last_seen = None
        if self.cache is None or (today, revision) == self.last_seen:
            return None
        events = book.all(revision)
        batch, overview = proposals(events, self.bindings, self.cache, today)
        result = book.add(batch, expected=revision) if batch else None
        self.last_seen = (today, result["revision"] if result else revision)
        self.status = overview
        return result
