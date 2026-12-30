"""Strict event contracts. Unknown contexts, dimensions and ranges never silently pass."""

import json
import math
import re
from datetime import date
from decimal import Decimal

ID = re.compile(r"[a-z0-9][a-z0-9_.:-]{0,119}")
FIELDS = {
    "idea": "title field kind observation cause rival test needs alternatives source origin accept salvage system excludes requires packet photometry",
    "evidence": "title field text source grade offers requires excludes failed system until orbit planet from_lead panel screen replication",
    "trial": "idea using verdict text source observed system route",
    "review": "idea target useful text",
    "contrast": "study protocol field method_a method_b metric unit op target case arm value source",
    "withdraw": "target text",
    "challenge": "target text source",
}
KINDS = ("experiment", "design", "question", "discovery")
MAX_LOGICAL = 10
# Exact multipliers. Unknown units compare only to the identical spelling.
SCALES = {
    "seconds": {
        "s": 1,
        "ms": "0.001",
        "us": "0.000001",
        "µs": "0.000001",
        "ps": "1e-12",
        "ns": "1e-9",
        "min": 60,
        "h": 3600,
    },
    "length": {
        "m": 1,
        "cm": "0.01",
        "mm": "0.001",
        "µm": "1e-6",
        "um": "1e-6",
        "nm": "1e-9",
        "km": 1000,
    },
    "power": {"W": 1, "mW": "0.001", "µW": "0.000001", "kW": 1000, "MW": 1000000},
    "mass": {"kg": 1, "g": "0.001", "mg": "0.000001"},
    "area": {"m²": 1, "m2": 1, "cm²": "0.0001", "cm2": "0.0001", "mm²": "1e-6"},
    "energy": {"J": 1, "mJ": "0.001", "Wh": 3600, "kWh": 3600000},
    "bytes": {
        "B": 1,
        "byte": 1,
        "bytes": 1,
        "kB": 1000,
        "KiB": 1024,
        "MB": 1000000,
        "MiB": 1048576,
        "bit": "0.125",
    },
    "sample rate": {"S/s": 1, "kS/s": 1000, "MS/s": 1000000, "GS/s": 1000000000},
    "cycles": {"Hz": 1, "kHz": 1000, "MHz": 1000000, "GHz": 1000000000},
    "fraction": {"%": "0.01", "fraction": 1},
}
UNITS = {
    u: (dimension, Decimal(str(k)))
    for dimension, group in SCALES.items()
    for u, k in group.items()
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def string(s, label, maximum=4096):
    check(
        isinstance(s, str)
        and s == s.strip()
        and 0 < len(s) <= maximum
        and not any(ord(c) < 32 and c not in "\n\t" for c in s),
        f"Supply {label} as nonempty text up to {maximum} characters without outer whitespace.",
    )
    try:
        s.encode("utf-8")
    except UnicodeError as exc:
        raise ValueError("Invalid Unicode") from exc


def identifier(s):
    check(isinstance(s, str) and ID.fullmatch(s), "Use a short lower-case identifier.")


def day(s):
    check(
        isinstance(s, str) and len(s) == 10 and date.fromisoformat(s).isoformat() == s,
        "Use a date in YYYY-MM-DD format.",
    )
    return s


def number(v):
    check(
        type(v) in (int, float)
        and abs(v) <= 1e18
        and (v == 0 or abs(v) >= 1e-18)
        and math.isfinite(v),
        "Use a finite numeric measurement between 1e-18 and 1e18 in magnitude, or zero.",
    )


def measurement(obj, need):
    allowed = {"metric", "value", "unit", "where"} | ({"op", "same"} if need else set())
    check(isinstance(obj, dict) and not set(obj) - allowed, "Unrecognized measurement field.")
    identifier(obj.get("metric"))
    string(obj.get("unit"), "a unit", 32)
    if need:
        check(obj.get("op") in ("<=", ">=", "="), "Use <=, >= or = as the comparison.")
        number(obj.get("value"))
        if "same" in obj:
            identifier(obj["same"])
    elif isinstance(obj.get("value"), list):
        v = obj["value"]
        check(len(v) == 2, "Supply an interval with two endpoints.")
        for endpoint in v:
            number(endpoint)
        check(v[0] <= v[1], "The lower endpoint must come first.")
    else:
        number(obj.get("value"))
    where = obj.get("where", {})
    check(isinstance(where, dict) and len(where) <= 16, "Conditions must be a small object.")
    for k, v in where.items():
        identifier(k)
        string(v, "a condition", 150)


def measures(xs, need=True):
    check(
        isinstance(xs, list) and len(xs) <= MAX_LOGICAL,
        "Supply a list of up to ten measurements.",
    )
    for m in xs:
        measurement(m, need)


def ids(xs):
    check(isinstance(xs, list) and len(xs) <= 64, "Expected a list of record IDs.")
    for x in xs:
        identifier(x)
    check(len(set(xs)) == len(xs), "Duplicate IDs.")


def routes(idea):
    return [idea.get("needs", []) + extra for extra in (idea.get("alternatives") or [[]])]


def validate(event):
    check(isinstance(event, dict), "Each record must be an object.")
    t = event.get("type")
    check(isinstance(t, str) and t in FIELDS, "Unknown record type.")
    bad = set(event) - {"id", "date", "type"} - set(FIELDS[t].split())
    check(not bad, f"Unknown {t} fields {sorted(bad)}")
    identifier(event.get("id"))
    day(event.get("date"))
    for k in (
        "title",
        "field",
        "text",
        "cause",
        "observation",
        "rival",
        "test",
        "source",
        "failed",
    ):
        if k in event:
            string(event[k], k, {"field": 100, "title": 400, "text": 16000}.get(k, 4096))
    if t == "contrast":
        from .contrasts import validate_contrast

        validate_contrast(event)
        return event
    required = {
        "idea": "title field observation",
        "evidence": "title field text source grade",
        "trial": "idea using verdict text source observed",
        "review": "idea target useful",
        "withdraw": "target text",
        "challenge": "target text source",
    }
    for k in required[t].split():
        check(k in event, "Missing " + k)
    for k in ("target", "idea", "system", "from_lead", "origin"):
        if k in event:
            identifier(event[k])
    for k in ("using", "excludes"):
        if k in event:
            ids(event[k])
            check(event["id"] not in event[k], "A record cannot reference itself.")
    for k in ("needs", "offers", "requires", "observed", "accept", "salvage"):
        if k in event:
            measures(event[k], k in ("needs", "requires", "accept"))
    if "replication" in event:
        from .replication import check_fields
        check_fields(event)
    if "screen" in event:
        from .screen_watch import check_attachment

        check_attachment(event)
    if "panel" in event:
        from .panels import validate_receipt

        check(event.get("grade") == "measured", "A panel requires a measured result.")
        validate_receipt(event["panel"])
    if "photometry" in event or "planet" in event or "orbit" in event:
        from .transits import validate_attachment

        validate_attachment(event)
    if t == "idea":
        check(event.get("kind", "experiment") in KINDS, "Invalid kind of work.")
        if "packet" in event:
            from .codec import validate_packet

            packet = event["packet"]
            check(
                isinstance(packet, dict) and set(packet) == {"words", "budget"},
                "Invalid packet archive.",
            )
            validate_packet(packet["words"])
            check(
                type(packet["budget"]) is int and 1 <= packet["budget"] <= 65535,
                "Invalid packet budget.",
            )
        if event.get("salvage"):
            check(event.get("source"), "Reusable results need a source.")
        alts = event.get("alternatives", [])
        check(isinstance(alts, list) and len(alts) <= 6, "Supply up to six alternative routes.")
        for items in alts:
            measures(items)
            check(
                items and len(items) + len(event.get("needs", [])) <= 10,
                "Invalid alternative route.",
            )
    if t == "evidence":
        check(event["grade"] in ("lead", "reported", "measured"), "Select a source grade.")
        if "from_lead" in event:
            check(event["grade"] == "reported", "A source review records a reported result.")
        if event["grade"] == "lead":
            check(
                not event.get("offers") and not event.get("requires"),
                "A lead cannot certify a measurement.",
            )
        else:
            check(event.get("offers"), "Supply offers or save a lead.")
        if "until" in event:
            check(day(event["until"]) >= event["date"], "Expiry predates evidence.")
    if t == "review":
        check(type(event["useful"]) is bool, "Feedback must be true or false.")
    if t == "trial":
        if "route" in event:
            check(type(event["route"]) is int and event["route"] >= 0, "Invalid route index.")
        check(event["verdict"] in ("pass", "fail", "uncertain"), "Invalid verdict.")
        check(
            event["using"] and event["observed"], "Record the components and actual measurements."
        )
    return event


def relate(event, previous):
    # Links are resolved only to earlier journal entries, even for late-arriving records.
    t = event["type"]

    def ref(key, wanted):
        item = previous.get(key)
        check(
            item and item["type"] in wanted and item["date"] <= event["date"],
            f"Missing, later or incompatible reference {key}.",
        )
        return item

    if "replication" in event:
        from .replication import check_link
        check_link(event,previous)
    if "screen" in event:
        from .screen_watch import check_source
        check_source(event, previous)
    if t == "idea" and "origin" in event:
        record = ref(event["origin"], ("evidence",))
        check(
            record.get("grade") == "lead" and event.get("source"),
            "Choose a literature lead with its citation.",
        )
        check(
            not event.get("salvage"),
            "Record a reviewed measurement separately from the project draft.",
        )
    if t == "evidence" and "from_lead" in event:
        lead = ref(event["from_lead"], ("evidence",))
        check(lead.get("grade") == "lead", "A source review must refer to an earlier lead.")
    if t in ("withdraw", "challenge"):
        ref(
            event["target"],
            FIELDS if t == "withdraw" else ("evidence", "trial", "idea", "contrast"),
        )
    if t in ("review", "trial"):
        idea = ref(event["idea"], ("idea",))
        if t == "review":
            ref(event["target"], ("evidence",))
        else:
            for key in event["using"]:
                obj = ref(key, ("evidence", "idea"))
                check(
                    key != idea["id"] and (obj.get("offers") or obj.get("salvage")),
                    "Trial references need a reusable measurement.",
                )
            if idea["id"].startswith("next.") and idea.get("source","").startswith("Local panel · "):
                from .screen_watch import check_trial
                check_trial(event,idea,previous)
            check(any(routes(idea)), "A trial needs explicit targets.")
            if len(routes(idea)) > 1 and not idea.get("accept"):
                check(
                    "route" in event,
                    "Name the route tested when alternatives have different targets.",
                )
            check(
                event.get("route", 0) < len(routes(idea)), "Route is not present on the project."
            )
            verdict = observed_verdict(idea, event)
            check(event["verdict"] == verdict, f"Measurements imply '{verdict}'.")


def compare(need, offer):
    """Conservative, closed interval semantics. A straddling range is inconclusive."""
    if need["metric"] != offer["metric"]:
        return "metric"
    for key, value in need.get("where", {}).items():
        if offer.get("where", {}).get(key) != value:
            return "context"
    a, b = need["unit"], offer["unit"]
    if a == b:
        target_scale = data_scale = Decimal(1)
    else:
        if a not in UNITS or b not in UNITS or UNITS[a][0] != UNITS[b][0]:
            return "unit"
        target_scale, data_scale = UNITS[a][1], UNITS[b][1]
    target = Decimal(str(need["value"])) * target_scale
    value = offer["value"]
    lo, hi = value if isinstance(value, list) else (value, value)
    lo, hi = Decimal(str(lo)) * data_scale, Decimal(str(hi)) * data_scale
    if need["op"] == "<=":
        return "meets" if hi <= target else "miss" if lo > target else "uncertain"
    if need["op"] == ">=":
        return "meets" if lo >= target else "miss" if hi < target else "uncertain"
    return "meets" if lo == hi == target else "miss" if not lo <= target <= hi else "uncertain"


def aggregate(need, offers):
    results = {compare(need, o) for o in offers} - {"context", "unit", "metric"}
    if len(results) > 1:
        return "uncertain"
    return next(iter(results), "missing")


def observed_verdict(idea, trial):
    endpoints = [idea["accept"]] if idea.get("accept") else [routes(idea)[trial.get("route", 0)]]
    outcomes = [[aggregate(need, trial["observed"]) for need in route] for route in endpoints]
    if any(row and all(v == "meets" for v in row) for row in outcomes):
        return "pass"
    if outcomes and all("miss" in row for row in outcomes):
        return "fail"
    return "uncertain"


def loads(raw):
    def unique(pairs):
        d = dict(pairs)
        check(len(pairs) == len(d), "Duplicate JSON key.")
        return d

    return json.loads(
        raw,
        object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Non-finite number.")),
    )
