"""Prioritize a fixed set of expensive checks from archived negative measurements."""

from math import gcd
from pathlib import Path

from .codec import validate_packet
from .schema import check, identifier, loads
from .triage import MISSING, priority, signature


def rank(rows, objective, slots):
    check(type(slots) is int and slots > 0, "Choose a positive slot count.")
    check(objective in ("repair", "interaction"), "Select repair or interaction.")
    check(isinstance(rows, list) and len(rows) <= 5000, "Use a batch of up to 5,000 packets.")
    cases = []
    skipped = []
    seen = set()
    inputs = set()
    for row in rows:
        check(
            isinstance(row, dict) and set(row) == {"id", "words", "old_minimum", "budget"},
            "Use id, words, old_minimum and budget on every row.",
        )
        key = row["id"]
        identifier(key)
        check(key not in seen, "Duplicate packet ID.")
        seen.add(key)
        words = validate_packet(row["words"])
        old = row["old_minimum"]
        check(
            type(old) is int and 1 <= old <= 260 and type(row["budget"]) is int,
            "Supply a measured original minimum in bytes and a numeric byte limit.",
        )
        sig = signature(words)
        if row["budget"] != 96 or old <= 96 or MISSING not in words:
            skipped.append({"id": key, "reason": "Outside the model population"})
        elif objective == "interaction" and gcd(*(v for v in words if v != MISSING)) <= 1:
            skipped.append(
                {"id": key, "reason": "Exact scale has no effect. A joint-only fit is impossible."}
            )
        elif sig in inputs:
            skipped.append({"id": key, "reason": "Repeated payload"})
        else:
            inputs.add(sig)
            scores = priority(words, old)
            cases.append(
                dict(
                    id=key,
                    score=scores[objective],
                    scores=scores,
                    signature=sig,
                    old_minimum=old,
                    missing=words.count(MISSING),
                )
            )
    cases.sort(key=lambda r: (-r["score"], r["signature"]))
    return dict(
        objective=objective,
        eligible=len(cases),
        selected=cases[:slots],
        skipped=skipped,
        caveat="Advisory score from declared prior measurements. No new trial has run.",
    )


def read_rank(path, objective, slots):
    with Path(path).open("rb") as f:
        blob = f.read(8_000_001)
    check(len(blob) <= 8_000_000, "Limit a priority file to 8 MB.")
    text = blob.decode("utf-8-sig").strip()
    return rank(
        loads(text) if text.startswith("[") else [loads(s) for s in text.splitlines() if s.strip()],
        objective,
        slots,
    )
