"""A narrowly scoped execution adapter. An article alone cannot authorize a computation.

Accept only the two lossless packet transformations and fixed transit timing checks.
No Python expressions, shell commands, external paths or network locations are interpreted.
"""

from datetime import date
from hashlib import sha256
from math import gcd
from struct import pack

from .codec import PAIRS, SINGLES, label, measured, validate_packet
from .planner import Index, active_at
from .retry import WEIGHTS
from .transfer import ARMS, MISSING, forecast, pack_words, prepare, sizes, unpack_words

METHODS = {
    "positions": (
        "Separate missing positions",
        1,
        "Flag missing samples, encode their positions and restore every flag after decoding.",
        "https://arrow.apache.org/docs/22.0/format/Columnar.html",
    ),
    "scale": (
        "Preserve the exact scale",
        2,
        "Remove only a common integer divisor and store its value to reverse the operation.",
        "Second Wind · secondwind/transfer.py · exact integer scaling",
    ),
}


def capability(key, when=None):
    title, _, text, source = METHODS[key]
    return dict(
        type="evidence",
        id="method." + key + ".v1",
        date=when or date.today().isoformat(),
        title=title,
        field="Columnar storage" if key == "positions" else "Measurement systems",
        text=text,
        grade="measured",
        source=source,
        offers=[dict(metric="local_method", value=1, unit="version", where={"operation": key})],
    )


def eligible(records, when):
    index = Index(active_at(records, when))
    ids = {}
    for key, (_, bit, *_) in METHODS.items():
        record = index.by_id.get(capability(key)["id"])
        if (
            record
            and record["id"] not in index.challenges
            and record == capability(key, record["date"])
        ):
            ids[bit] = record
    return index, ids


def replay_key(idea, arm):
    return "recheck." + sha256(idea["id"].encode()).hexdigest()[:24] + "." + str(arm)


def pending(records, when):
    ids = {e["id"] for e in records}
    index, enabled = eligible(records, when)
    available = sum(enabled)
    if not available:
        return
    for e in index.by_id.values():
        if e["type"] != "idea" or "packet" not in e or e["id"] in index.challenges:
            continue
        if not any(
            m["metric"] == "local_roundtrip" for path in e.get("alternatives", []) for m in path
        ):
            continue
        if e["id"] + ".result" not in index.by_id:
            continue
        if index.by_id[e["id"] + ".result"].get("verdict") != "fail":
            continue
        words = e["packet"]["words"]
        possible = (1 if MISSING in words else 0) + (
            2 if gcd(*(v for v in words if v != MISSING)) > 1 else 0
        )
        for arm in (1, 2, 3):
            key = replay_key(e, arm)
            if (arm & available & possible) == arm and key + ".test" not in ids:
                yield e, arm, [enabled[t] for t in (1, 2) if arm & t]


def observed(idea, arm, methods, when):
    """Choose one transformed pair before measuring new combinations. Check old search too."""
    words = validate_packet(idea["packet"]["words"])
    budget = idea["packet"]["budget"]
    key = replay_key(idea, arm)
    frame = {"frame": idea["id"]}
    prior = min(min(measured(words, m) for m in SINGLES), min(sizes(words, 0)))
    overhead, expanded = prepare(words, arm)
    predictions = forecast(expanded)
    j = min(range(len(PAIRS)), key=predictions.__getitem__)
    first = pack_words(words, arm, PAIRS[j])
    if unpack_words(first) != words:
        raise RuntimeError("First replay did not reproduce the readings.")
    # Do not attribute a recovery to a new method if an existing pair was sufficient.
    if prior <= budget:
        return [
            dict(
                type="evidence",
                id=key + ".test",
                title="Original search already fits · " + idea["id"],
                text=f"An original pair already uses {prior} bytes. Check the existing combinations first.",
                source=idea["id"],
                field="Telemetry",
                grade="lead",
                date=when,
            )
        ]
    best = min(sizes(words, arm))
    trace = sha256(pack("<128h", *words)).hexdigest()[:16]
    model = sha256((WEIGHTS / "signal.json").read_bytes()).hexdigest()[:16]
    source = f"Local recheck · {trace} · signal weights {model} · {ARMS[arm]}"
    conditions = [dict(**o, op="=") for method in methods for o in method["offers"]]
    receipt = dict(
        type="evidence",
        id=key,
        date=when,
        title=ARMS[arm] + " on " + idea["title"][:320],
        field="Local computation",
        text=f"Original search minimum {prior} bytes. The new representation "
        f"adds {len(overhead) - 1} bytes of side information. Best of 20 updated pairs used {best} bytes.",
        source=source,
        grade="measured",
        requires=conditions,
        offers=[dict(metric="local_roundtrip", value=128, unit="words", where=frame)],
    )
    n = len(first)
    trial = dict(
        type="trial",
        id=key + ".test",
        idea=idea["id"],
        date=when,
        verdict="pass" if n <= budget else "fail",
        using=[key] + [m["id"] for m in methods],
        source=source,
        text=f"{ARMS[arm]} with {label(PAIRS[j])} took {n} bytes including side information. "
        f"All 128 words matched. Best original result was {prior} bytes.",
        observed=[
            dict(metric="packet_size", value=n, unit="B", where=frame),
            dict(metric="matching_words", value=128, unit="words", where=frame),
        ],
    )
    return [receipt, trial]


def recheck(book, batch=4, when=None):
    """Advance a bounded batch. Receipt IDs prevent submitting the same effect twice."""
    when = when or date.today().isoformat()
    rows = []
    from . import transits

    events = book.all()
    jobs = 0
    for idea, orbit in transits.pending(events, when):
        if jobs >= batch:
            break
        rows.append(transits.observe(idea, orbit, when))
        jobs += 1
    for n, (idea, arm, methods) in enumerate(pending(events, when)):
        if n + jobs >= batch:
            break
        rows.extend(observed(idea, arm, methods, when))
    return book.add(rows) if rows else None
