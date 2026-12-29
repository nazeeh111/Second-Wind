"""User-owned calibration tables, replayable proofs and incremental checks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

from .journal import canonical, fingerprint
from .library import margins
from .minimum import extend, minimum_team, replay_proof, restrict, signed_test
from .partners import Group
from .planner import active_at
from .schema import check, loads

SCALE = 1000000
LIMIT = 8000000
FORMAT = "second-wind/mixture/1"
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._:+/-]{0,79}")
DECIMAL = re.compile(r"([+-]?)([0-9]{1,12})(?:\.([0-9]{1,6}))?")


def micro(text):
    m = DECIMAL.fullmatch(text)
    check(m, "Use ordinary decimals with at most six fractional digits.")
    return (-1 if m[1] == "-" else 1) * (int(m[2]) * SCALE + int((m[3] or "").ljust(6, "0")))


def read(path):
    check(path.is_file() and not path.is_symlink(), "Read a regular local file.")
    with path.open("rb") as f:
        raw = f.read(LIMIT + 1)
    check(len(raw) <= LIMIT, "Use a table or receipt of at most 8 MB.")
    return raw.decode("utf-8-sig")


@dataclass(frozen=True)
class Table:
    target: str
    methods: tuple[str, ...]
    ids: frozenset[str]
    groups: tuple[Group, ...]
    frame: str
    columns: tuple[str, ...]

    def signature(self, count=None):
        return fingerprint([self.frame, self.methods[:count], self.columns[:count]])


def parse(text):
    check(isinstance(text, str) and len(text.encode()) <= LIMIT, "Use a table of at most 8 MB.")
    rows = (
        text.removeprefix("\ufeff")
        .strip("\r\n")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .split("\n")
    )
    check(2 <= len(rows) <= 20001, "Use one to 20,000 complete observations.")
    header = [s.strip() for s in rows[0].split(",")]
    check(
        header[:3] == ["id", "group", "observed"]
        and len(header) >= 6
        and header[3] in ("reference", "budget"),
        "Begin with id,group,observed,reference or id,group,observed,budget and at least two methods.",
    )
    methods = tuple(header[4:])
    check(
        len(methods) <= 16
        and len(set(header)) == len(header)
        and all(map(LABEL.fullmatch, methods)),
        "Use 2 to 16 different short, plain method names.",
    )
    frame = []
    seen = set()
    errors = {}
    limits = {}
    for pos, line in enumerate(rows[1:], 2):
        fields = [s.strip() for s in line.split(",")]
        check(len(fields) == len(header), f"Row {pos} must supply every column.")
        key, name = fields[:2]
        check(
            LABEL.fullmatch(name) and LABEL.fullmatch(key) and key not in seen,
            f"Row {pos} needs a unique ID and a group. Use plain text without quotes.",
        )
        seen.add(key)
        try:
            y, reference, *predicted = map(micro, fields[2:])
        except ValueError as exc:
            raise ValueError(f"Row {pos}. {exc}") from exc
        limit = abs(reference - y) if header[3] == "reference" else reference
        check(limit >= 0, "Error budgets must be nonnegative.")
        frame.append([key, name, y, reference])
        limits[name] = limits.get(name, 0) + limit
        if name not in errors:
            check(len(errors) < 24, "Use at most 24 groups.")
            errors[name] = [[] for _ in methods]
        for col, x in zip(errors[name], predicted, strict=True):
            col.append(x - y)
    groups = tuple(
        Group(name, limits[name], tuple(map(tuple, cols))) for name, cols in errors.items()
    )
    columns = tuple(fingerprint([g.errors[i] for g in groups]) for i in range(len(methods)))
    return Table(
        header[3], methods, frozenset(seen), groups, fingerprint([header[3], frame]), columns
    )


def receipt(table, proof):
    return {
        "format": FORMAT,
        "methods": list(table.methods),
        "signature": table.signature(),
        # JSON text keeps large integer weights exact across JavaScript notebook exports.
        "proof": canonical(proof),
    }


def validate_receipt(memo):
    check(
        isinstance(memo, dict)
        and memo.get("format") == FORMAT
        and set(memo) == {"format", "methods", "signature", "proof"},
        "Invalid mixture receipt.",
    )
    names = memo["methods"]
    check(
        isinstance(names, list)
        and 2 <= len(names) <= 16
        and all(isinstance(s, str) and LABEL.fullmatch(s) for s in names)
        and len(set(names)) == len(names)
        and isinstance(memo["signature"], str)
        and re.fullmatch("[0-9a-f]{64}", memo["signature"]),
        "Invalid receipt identity.",
    )
    check(isinstance(memo["proof"], str), "Expected an exact serialized proof.")
    p = loads(memo["proof"])
    check(
        isinstance(p, dict)
        and set(p) == {"status", "members", "weights", "blocked", "attempts"}
        and p["status"] in ("feasible", "blocked")
        and type(p["attempts"]) is int
        and 0 <= p["attempts"] <= 4096
        and isinstance(p["blocked"], (tuple, list))
        and len(p["blocked"]) <= 384,
        "Invalid mixture proof.",
    )
    check(len(canonical(memo)) <= 2000000, "Proof exceeds local record limit.")


def verify(table, memo):
    validate_receipt(memo)
    k = len(memo["methods"])
    check(
        table.signature(k) == memo["signature"] and list(table.methods[:k]) == memo["methods"],
        "Earlier identities, values, order or requirements changed. Treat this as a separate test.",
    )
    base = restrict(table.groups, range(k))
    proof = loads(memo["proof"])
    try:
        replay_proof(base, proof)
    except (LookupError, TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(
            "The earlier certificate does not verify on the supplied observations."
        ) from exc
    return proof


def extend_test(table, memo):
    """Replay the old proof on its own rows before scoring any additions."""
    proof = verify(table, memo)
    k = len(memo["methods"])
    if k == len(table.methods):
        return proof, {"state": "replayed"}
    if proof["status"] != "blocked":
        return None, {"state": "new search"}
    members, terms = proof["blocked"][-1]
    test, scores = signed_test(table.groups, members, terms)
    old_floor = min(scores[:k])
    check(old_floor > 0, "The prior proof does not exclude every earlier column.")
    result = test.update(old_floor, min(scores[k:]))
    result["entrants"] = list(table.methods[k:])
    result["state"] = "still blocked" if result["excluded"] else "needs test"
    # The same inequality is now a complete proof on the wider table.
    if result["excluded"]:
        return {**proof, "attempts": 0}, result
    return None, result


def fit(table, prior=None):
    proof, update = extend_test(table, prior) if prior is not None else (None, None)
    if proof is None:
        proof = minimum_team(table.groups).record()
    status = proof["status"]
    summary = {
        "status": status,
        "observations": len(table.ids),
        "groups": len(table.groups),
        "methods": list(table.methods),
        "target": table.target,
        "signature": table.signature(),
        "update": update,
        "searches": proof["attempts"],
        "mixture": [],
        "already_pass": [
            name
            for i, name in enumerate(table.methods)
            if all(g.loss(i) <= g.limit for g in table.groups)
        ],
    }
    if status == "undecided":
        return summary, None
    confirmed = replay_proof(table.groups, proof)
    if status == "blocked":
        bound = Fraction(confirmed["excess_at_least"]) / SCALE
        summary["excess_at_least"] = str(bound)
        summary["excess"] = float(bound)
    else:
        summary["minimum"] = confirmed["minimum"]
        summary["mixture"] = [
            {"method": table.methods[i], "weight": str(Fraction(w, sum(proof["weights"])))}
            for i, w in zip(proof["members"], proof["weights"], strict=True)
        ]
        summary["margins"] = {
            g.name: float(Fraction(v) / SCALE)
            for g, v in zip(table.groups, confirmed["group_margins"], strict=True)
        }
    return summary, receipt(table, proof)


def holdout(table, memo, later):
    proof = verify(table, memo)
    check(proof["status"] == "feasible", "No fitted mixture to check.")
    check(table.ids.isdisjoint(later.ids), "The later test repeats earlier observation IDs.")
    check(
        table.target == later.target
        and {g.name for g in table.groups} == {g.name for g in later.groups},
        "Keep the same groups and target definition.",
    )
    selected = [table.methods[i] for i in proof["members"]]
    check(set(selected) <= set(later.methods), "Include the selected methods by name.")
    members = [later.methods.index(x) for x in selected]
    full = extend(proof["weights"], members, len(later.methods))
    spare = margins(later.groups, full)
    passing = [
        later.methods[i] for i in members if all(g.loss(i) <= g.limit for g in later.groups)
    ]
    return {
        "observations": len(later.ids),
        "pass": min(spare) >= 0,
        "passing_members": passing,
        "margins": {g.name: float(x / SCALE) for g, x in zip(later.groups, spare, strict=True)},
    }


def analyze(file, prior=None, later=None, save=None):
    table = parse(read(file))
    existing = loads(read(prior)) if prior else None
    report, memo = fit(table, existing)
    if later:
        check(memo, "No confirmed selection to check.")
        report["later"] = holdout(table, memo, parse(read(later)))
    if save:
        check(memo, "No confirmed result to save.")
        validate_receipt(memo)
        body = canonical(memo) + "\n"
        with save.open("x", encoding="utf-8") as out:
            out.write(body)
        check(read(save) == body, "The saved receipt differs.")
    return report


def describe(summary):
    if summary["status"] == "blocked":
        return (
            "No fixed mixture passes. At least one group misses its mean error limit by "
            f"{summary['excess']:.6g} or more on this table (rounded display)."
        )
    mixes = ", ".join(x["method"] + " × " + x["weight"] for x in summary["mixture"])
    return f"Minimum methods needed on these rows is {summary['minimum']}. {mixes}."


def record(book, file, text, expected=None):
    """Monitor a table. Fingerprints cover all rows without adding them to the notebook."""
    check(file.lower().endswith(".partners.csv"), "Name the table EXAMPLE.partners.csv.")
    label = Path(file).name[: -len(".partners.csv")]
    check(LABEL.fullmatch(label), "Use a short plain name for the table.")
    table = parse(text)
    idea_id = "mix." + fingerprint([label, table.frame])[:28]
    version = idea_id + "." + table.signature()[:32]
    today = datetime.now(UTC).astimezone().date().isoformat()
    events = book.all()
    active = {r["id"]: r for r in active_at(events)}
    disputed = {r["target"] for r in active.values() if r["type"] == "challenge"}
    existing = {r["id"]: r for r in events}
    if version in existing:
        check(
            existing[version].get("panel", {}).get("signature") == table.signature()
            and version + ".test" in existing,
            "This panel ID already has different content.",
        )
        return {**book.add([], expected), "idea": idea_id}
    batch = []
    context = {"panel": idea_id}

    def fact(metric, goal=False, amount=1):
        value = {"metric": metric, "where": context, "unit": "flag", "value": amount}
        if goal:
            value["op"] = "="
        return value

    title = label + " · fixed mixture"
    if idea_id in existing:
        check(
            idea_id in active and idea_id not in disputed,
            "The earlier panel is inactive or challenged.",
        )
    else:
        batch.append(
            {
                "id": idea_id,
                "type": "idea",
                "kind": "experiment",
                "date": today,
                "field": "Calibration",
                "source": "Local estimates · " + label,
                "title": title,
                "observation": f"{len(table.ids)} observations in {len(table.groups)} groups. Keep every group inside its own mean absolute error limit.",
                "cause": "Several estimates can be biased in the same direction on the decisive rows.",
                "rival": "A method weak on its own may offset the shared errors.",
                "test": "Check one fixed mixture on these rows. Validate separately on later measurements.",
                "needs": [fact("panel.checked", True)],
                "accept": [fact("panel.fits", True)],
            }
        )
    prior = None
    for k in range(len(table.methods) - 1, 1, -1):
        old = idea_id + "." + table.signature(k)[:32]
        if old in active and old + ".test" in active and not {old, old + ".test"} & disputed:
            prior = active[old].get("panel")
            if prior is not None:
                break
    summary, memo = fit(table, prior)
    check(memo, "Search budget exhausted. The table remains undecided.")
    validate_receipt(memo)
    source = "Local mixture · " + label + " · " + table.signature()
    message = describe(summary)
    transition = summary["update"] or {}
    if transition.get("excluded"):
        message += " The earlier proof also excludes the new methods. No additional search ran."
    elif transition.get("minimum"):
        message += (
            " The earlier proof requires a combined share of at least "
            + transition["minimum"]
            + " from the new methods."
        )
    success = summary["status"] == "feasible"
    batch.append(
        {
            "id": version,
            "type": "evidence",
            "grade": "measured",
            "date": today,
            "title": label + f" · {len(table.methods)} estimates",
            "field": "Calibration",
            "text": ", ".join(table.methods) + ". " + message,
            "source": source,
            "offers": [fact("panel.checked")],
            "panel": memo,
        }
    )
    batch.append(
        {
            "id": version + ".test",
            "type": "trial",
            "idea": idea_id,
            "date": today,
            "using": [version],
            "verdict": "pass" if success else "fail",
            "text": message,
            "source": source,
            "observed": [fact("panel.fits", amount=int(success))],
        }
    )
    return {**book.add(batch, expected), "idea": idea_id}
