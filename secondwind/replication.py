"""Keep later failures separate from the calibration that produced a recipe."""

from datetime import UTC, datetime
from pathlib import Path

from .followthrough import assess
from .journal import fingerprint
from .partial import read_panel
from .planner import active_at
from .schema import check, identifier
from .screen_watch import fact, project, title


def binding(screen):
    proof = screen["proof"]
    chosen = proof["worst"] if proof["state"] == "reopened" else proof["prior"]
    return fingerprint([proof["input"], proof["state"], chosen["weights"]])


def filename(screen):
    return screen["name"] + "." + binding(screen)[:32] + ".later.csv"


def comparison(screen_record, later, today):
    item = screen_record["screen"]
    parent = screen_record["id"]
    result = assess(read_panel(item["table"]), item["proof"], later)
    passed = result["frozen"]["passed"]
    outcome = "passed" if passed else "missed a limit"
    alone = result["passing_alone"]
    first = (
        ("Also passed alone" if passed else "Passed alone") + " · " + ", ".join(alone)
        if alone
        else "No single method passed."
    )
    equal = (
        "Equal shares passed." if result["equal"]["passed"] else "Equal shares missed."
    )
    note = f"The unchanged recipe {outcome} on {len(later.rows)} other cases. {first} {equal}"
    return {
        "id": parent + ".later." + result["later"][:32],
        "type": "evidence",
        "grade": "measured",
        "date": today,
        "field": "Calibration",
        "title": item["name"] + " · follow-up",
        "source": "Frozen measurement recipe · " + binding(item),
        "offers": [fact(parent, "screen.transfer", int(passed))],
        "text": note,
        "replication": {"parent": parent, "table": later.csv()},
    }


def check_fields(event):
    payload = event["replication"]
    check(
        isinstance(payload, dict)
        and set(payload) == {"parent", "table"}
        and isinstance(payload["table"], str),
        "Follow-up requires a fixed parent and a test table.",
    )
    identifier(payload["parent"])


def check_link(event, previous):
    payload = event["replication"]
    src = previous.get(payload["parent"])
    check(
        src and "screen" in src and src["date"] <= event["date"],
        "Missing or later recipe.",
    )
    expected = comparison(src, read_panel(payload["table"]), event["date"])
    check(event == expected, "The saved follow-up does not match its frozen recipe.")


def remember(book, file, text, expected):
    parts = Path(file).name.rsplit(".", 3)
    check(
        len(parts) == 4
        and parts[2].lower() == "later"
        and parts[3].lower() == "csv"
        and len(parts[1]) == 32
        and all(c in "0123456789abcdef" for c in parts[1]),
        "Use the follow-up filename shown with the original recipe.",
    )
    key = project(title(parts[0] + ".screen.csv"))
    rows = book.all()
    active = active_at(rows)
    excluded = {item["target"] for item in active if item["type"] == "challenge"}
    by_id = {r["id"]: r for r in active if r["id"] not in excluded}
    candidates = [
        e
        for e in by_id.values()
        if "screen" in e
        and e["id"].startswith(key + ".")
        and e["screen"]["proof"]["state"] in ("already", "reopened")
        and binding(e["screen"])[:32] == parts[1]
    ]
    check(
        key in by_id and len(candidates) == 1,
        "The original recipe is missing, challenged or withdrawn. Check the filename.",
    )
    entry = comparison(
        candidates[0],
        read_panel(text),
        datetime.now(UTC).astimezone().date().isoformat(),
    )
    prior = next((r for r in rows if r["id"] == entry["id"]), None)
    if prior:
        check(
            entry["id"] in by_id and {**prior, "date": entry["date"]} == entry,
            "A different, challenged or withdrawn follow-up has this identifier.",
        )
    revision = len(rows) if expected is None else expected
    return {**book.add([] if prior else [entry], revision), "idea": key}


def reviews(index, key, latest):
    return [
        {
            "id": r["id"],
            "parent": r["replication"]["parent"],
            "current": r["replication"]["parent"] == latest,
            "passed": bool(r["offers"][0]["value"]),
        }
        for r in index.evidence
        if "replication" in r
        and r["replication"]["parent"].startswith(key + ".")
        and r["id"] not in index.challenges
    ]
