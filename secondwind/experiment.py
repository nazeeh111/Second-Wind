"""Archive a real interaction experiment, including the individual negative results."""

import json
from datetime import date

from .journal import fingerprint
from .retry import WEIGHTS, trial
from .schema import check


def packet_events(seq, budget, name, *, when=None):
    when = when or date.today().isoformat()
    test = trial(seq, budget)
    check(
        test["stranded"],
        "An individual method already fits this limit. No failed pair was archived.",
    )
    check(isinstance(name, str) and 0 < len(name.strip()) <= 120, "Name the measurement series.")
    name = name.strip()
    packet = {"words": list(seq), "budget": budget}
    prefix = "run." + fingerprint([packet, name, when])[:16]
    source = f"Local packet {prefix} · {name}"
    frame = {"frame": prefix}

    def fact(metric, value, unit, op=None, **conditions):
        m = dict(metric=metric, value=value, unit=unit, where={**frame, **conditions})
        if op:
            m["op"] = op
        return m

    root = dict(
        type="idea",
        id=prefix,
        kind="design",
        date=when,
        source=source,
        field="Telemetry",
        title=f"{name} · {budget} bytes",
        packet=packet,
        observation=f"The best individual attempt used {test['best_single']} bytes for 128 words.",
        cause="Prediction alone keeps the word width. Coding alone may spend bits on a stable offset.",
        rival="Residual spikes could make the pair larger than either part.",
        test="Check wire size including all headers and compare every decoded sample.",
        alternatives=[
            [
                fact("predictor_roundtrip", 128, "words", "="),
                fact("coder_roundtrip", 128, "words", "="),
            ],
            [fact("local_roundtrip", 128, "words", "=")],
        ],
        accept=[fact("packet_size", budget, "B", "<="), fact("matching_words", 128, "words", "=")],
    )
    records = [root]
    using = []
    for kind, row in zip(
        ("predictor", "coder"), [a for a in test["attempts"] if a["component"]], strict=True
    ):
        key = prefix + "." + kind
        using.append(key)
        records.append(
            dict(
                type="idea",
                id=key,
                date=when,
                kind="experiment",
                source=source,
                field="Telemetry",
                title=row["name"] + " alone · " + name,
                observation=f"{row['bytes']} bytes for {name}. All readings survived.",
                salvage=[fact(kind + "_roundtrip", 128, "words")],
                needs=[fact("packet_size", budget, "B", "<=", method=row["name"])],
            )
        )
        records.append(
            dict(
                type="evidence",
                id=key + ".size",
                date=when,
                source=source,
                field="Telemetry",
                title=row["name"] + " on " + name,
                text="Measured after a complete round trip.",
                grade="measured",
                offers=[fact("packet_size", row["bytes"], "B", method=row["name"])],
            )
        )
    records.append(
        dict(
            type="trial",
            id=prefix + ".result",
            using=using,
            idea=prefix,
            source=source,
            date=when,
            verdict="pass" if test["fits"] else "fail",
            text=f"{test['method']} took {test['bytes']} bytes. All 128 words matched.",
            observed=[
                fact("packet_size", test["bytes"], "B"),
                fact("matching_words", 128, "words"),
            ],
        )
    )
    return records


def simulated_packet():
    """Generate a gap on a coarse measurement scale without storing any field readings."""
    from random import Random

    rng = Random(42)
    result = []
    level = 170
    for i in range(128):
        level += rng.randint(-4, 4)
        result.append(-32768 if i == 44 else level * 10)
    return result


def examples():
    path = WEIGHTS.parent / "examples.json"
    if path.is_file():
        return json.loads(path.read_text())
    clean = [8101 + i * 5 + ((i * 11) % 7) for i in range(128)]
    blocked = simulated_packet()
    return {
        k: dict(name=name, words=words, trial=trial(words, 96, all_pairs=True))
        for k, name, words in [
            ("rescue", "Illustrative ramp", clean),
            ("blocked", "Illustrative stream with a gap", blocked),
        ]
    }


def seed(book):
    if book.revision() == 0:
        book.add(json.loads((WEIGHTS.parent / "notebook.json").read_text()), seed=True)
    return book
