"""Append verified panel revisions to a notebook as new readings arrive."""

import re
from datetime import UTC, datetime
from pathlib import Path

from .journal import fingerprint
from .partial import read_panel
from .planner import active_at
from .schema import check
from .screen import answer, screen
from .screenproof import verify

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,69}")


def title(file):
    name = Path(file).name
    prefix = name.rsplit(".", 2)[0]
    check(
        NAME.fullmatch(prefix) and prefix == prefix.strip(),
        "Use a short study name before the file suffix.",
    )
    return prefix


def project(label):
    return "next." + fingerprint([label.casefold()])[:28]


def check_attachment(event):
    obj = event["screen"]
    check(
        event["type"] == "evidence"
        and event.get("grade") == "measured"
        and isinstance(obj, dict)
        and set(obj) == {"name", "table", "proof"}
        and isinstance(obj["name"], str)
        and obj["name"] == obj["name"].strip()
        and NAME.fullmatch(obj["name"]),
        "A screen requires a named table and its proof.",
    )
    table = read_panel(obj["table"])
    state = verify(table, obj["proof"])
    key = project(obj["name"])
    check(
        event["id"] == key + "." + table.identity()[:32]
        and event.get("offers") == [fact(key, "screen.settled", int(state != "open"))],
        "The attachment does not support this record.",
    )


def fact(key, name, value, need=False):
    item = {"metric": name, "value": value, "unit": "flag", "where": {"panel": key}}
    if need:
        item["op"] = "="
    return item


def check_source(event, previous):
    obj = event["screen"]
    key = project(obj["name"])
    origin = previous.get(key)
    table = read_panel(obj["table"])
    check(
        origin
        and origin["type"] == "idea"
        and origin["date"] <= event["date"]
        and event["source"]
        == origin.get("source")
        == "Local panel · " + table.identity(history=True)
        and origin.get("needs") == [fact(key, "screen.settled", 1, True)]
        and origin.get("accept") == [fact(key, "screen.fits", 1, True)],
        "The measurement record has no matching study or the setup changed.",
    )


def check_trial(event, idea, previous):
    key = idea["id"]
    check(len(event["using"]) == 1, "A panel result needs its own verified evidence.")
    source = previous[event["using"][0]]
    state = source.get("screen", {}).get("proof", {}).get("state")
    ok = state in ("reopened", "already")
    check(
        source["id"].startswith(key + ".")
        and (ok or state == "blocked")
        and event["observed"] == [fact(key, "screen.fits", int(ok))],
        "The proposed outcome differs from the verified panel decision.",
    )


def active_screen(records, key):
    active = active_at(records)
    challenged = {r["target"] for r in active if r["type"] == "challenge"}
    return next(
        (
            r
            for r in reversed(active)
            if "screen" in r
            and r["id"].startswith(key + ".")
            and r["id"] not in challenged
        ),
        None,
    )


def record(book, file, text, expected=None):
    if file.lower().endswith(".later.csv"):
        from .replication import remember

        return remember(book, file, text, expected)
    label = title(file)
    key = project(label)
    records = book.all()
    indexed = {r["id"]: r for r in records}
    current = active_screen(records, key)
    active = active_at(records)
    if key in indexed:
        check(
            any(x["id"] == key for x in active)
            and not any(
                x.get("target") == key and x["type"] == "challenge" for x in active
            ),
            "The study is withdrawn or challenged. Resolve it before adding readings.",
        )
    prior = read_panel(current["screen"]["table"]) if current else None
    if file.lower().endswith(".readings.csv"):
        check(prior is not None, "Import the matching .screen.csv first.")
        table = answer(prior, text, bound=True)
    else:
        check(file.lower().endswith(".screen.csv"), "Use a .screen.csv table.")
        table = read_panel(text)
    base = table.identity(history=True)
    version = key + "." + table.identity()[:32]
    if version in indexed:
        check(
            indexed[version].get("screen", {}).get("proof", {}).get("input")
            == table.identity(),
            "The same ID has different evidence.",
        )
        return {**book.add([], expected), "idea": key}
    if key in indexed:
        check(
            indexed[key].get("source") == "Local panel · " + base,
            "Earlier columns or the test changed. Choose a new study name.",
        )
    if prior:
        check(
            base == prior.identity(history=True),
            "Earlier observations, budgets or labels changed.",
        )
        for r, old in zip(table.rows, prior.rows, strict=True):
            check(
                old.trial is None
                or r.trial
                and old.trial[0] <= r.trial[0] <= r.trial[1] <= old.trial[1],
                f"The update widens or contradicts {r.id}. Correct the record or start a new study.",
            )
    info, proof, _ = screen(table)
    check(proof, "The numerical search stopped without a proof.")
    today = datetime.now(UTC).astimezone().date().isoformat()
    batch = []
    shared = {"date": today, "field": "Calibration", "source": "Local panel · " + base}
    if key not in indexed:
        batch.append(
            {
                **shared,
                "type": "idea",
                "id": key,
                "title": label + " · " + table.methods[-1],
                "kind": "experiment",
                "observation": f"Can {table.methods[-1]} and the earlier estimates meet every group limit on {len(table.rows)} cases?",
                "cause": "The earlier estimates may share errors on the same cases.",
                "rival": "An alternative with different errors might change the outcome.",
                "test": "Use one fixed set of weights for every case. Check the result on separate observations before relying on it.",
                "needs": [fact(key, "screen.settled", 1, True)],
                "accept": [fact(key, "screen.fits", 1, True)],
            }
        )
    pending = info["state"] == "open"
    line = info["verdict"] + "."
    if pending:
        ask = info["next"][0]
        line += f" Next reading · {table.methods[-1]} on {ask['id']} ({ask['group']})."
        q = info.get("first_reading", {})
        window = q.get("guarantees", {})
        if window.get("from") is not None and window.get("through") is not None:
            a, b = window["from"], window["through"]
            line += f" From {a} to {b}, a blend works for all remaining values."
    if info.get("recipe"):
        line += " " + " + ".join(
            x["method"] + " × " + x["fraction"] for x in info["recipe"]
        )
    batch.append(
        {
            **shared,
            "type": "evidence",
            "grade": "measured",
            "id": version,
            "title": label + f" · {info['remaining']} unresolved readings",
            "text": line,
            "offers": [fact(key, "screen.settled", int(not pending))],
            "screen": {"name": label, "table": table.csv(), "proof": proof},
        }
    )
    if not pending:
        fits = info["state"] in ("reopened", "already")
        batch.append(
            {
                "date": today,
                "source": shared["source"],
                "type": "trial",
                "id": version + ".test",
                "idea": key,
                "using": [version],
                "text": line,
                "verdict": "pass" if fits else "fail",
                "observed": [fact(key, "screen.fits", int(fits))],
            }
        )
    revision = len(records) if expected is None else expected
    return {**book.add(batch, revision), "idea": key}


def latest(index, idea):
    return next(
        (
            r["id"]
            for r in reversed(index.evidence)
            if r.get("screen")
            and r["id"].startswith(idea["id"] + ".")
            and r["id"] not in index.challenges
        ),
        None,
    )
