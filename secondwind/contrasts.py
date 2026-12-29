"""Learn from matched 2 x 2 trials. Preserve all four cells and every contributing source."""

import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from io import StringIO
from math import fsum

from .schema import check, identifier, number, string

ARMS = ("base", "a", "b", "both")
FAMILY = ("study", "protocol", "field", "method_a", "method_b", "metric", "unit", "op", "target")
HEAD = ["id", "date", *FAMILY, "case", "arm", "value", "source"]
KEYS = {
    "cell_missing": "Incomplete controls",
    "pair_open": "Awaiting joint test",
    "cell_conflict": "Conflicting results",
    "joint_only": "Both required",
    "single_fits": "Simpler route fits",
    "none_fit": "No fit",
    "base_fits": "Already fits",
}


def validate_contrast(e):
    for k in (*FAMILY, "case", "arm", "value", "source"):
        check(k in e, "Missing trial field " + k)
    for k in ("study", "case", "metric"):
        identifier(e[k])
    for k in ("protocol", "method_a", "method_b", "unit"):
        string(e[k], k, 150)
    check(e["method_a"] != e["method_b"], "Use two distinct interventions.")
    check(e["arm"] in ARMS, "Use base, a, b or both.")
    check(e["op"] in (">=", "<="), "Use a numeric upper or lower target.")
    for k in ("target", "value"):
        number(e[k])


def from_table(raw):
    from .schema import validate

    reader = csv.DictReader(StringIO(raw, newline=""))
    check(
        reader.fieldnames and sorted(reader.fieldnames) == sorted(HEAD),
        "Use the headers from examples/shunyi.trials.csv.",
    )
    rows = []
    for j, r in enumerate(reader, 2):
        try:
            check(None not in r and None not in r.values(), "Incomplete row.")
            item = {k: v.strip() for k, v in r.items()}
            for k in ("target", "value"):
                d = Decimal(item[k])
                check(d.is_finite() and abs(d) <= Decimal("1e18"), "Unexpected number.")
                item[k] = int(d) if d == d.to_integral() else float(d)
                check(Decimal(str(item[k])) == d, "Unexpected numeric precision.")
            rows.append(validate(dict(item, type="contrast")))
        except (ValueError, ArithmeticError) as exc:
            raise ValueError(f"Trial row {j} failed. {exc}") from exc
    check(rows, "There are no trials in this table.")
    return rows


def key(e):
    return tuple(e[k] for k in FAMILY)


def case_id(e):
    values = (*key(e), e["case"])
    raw = json.dumps(
        [*values[:-2], str(Decimal(str(e["target"])).normalize()), e["case"]], ensure_ascii=False
    )
    return "pair." + hashlib.sha256(raw.encode()).hexdigest()[:20]


def condition(row):
    """Outcomes stay on the declared scale. Positive residual means extra improvement."""
    op = 1 if row["op"] == ">=" else -1
    goal = Decimal(str(row["target"]))
    values = row["values"]
    if any(len(v) > 1 for v in values.values()):
        return "cell_conflict"
    if not all(values[k] for k in ARMS[:3]):
        return "cell_missing"
    a, b, c = (Decimal(str(values[k][0])) for k in ARMS[:3])
    baseline = b + c - a
    row["additive"] = float(baseline)
    if values["both"]:
        actual = Decimal(str(values["both"][0]))
        row["extra"] = float(op * (actual - baseline))
    if op * (a - goal) >= 0:
        return "base_fits"
    if op * (b - goal) >= 0 or op * (c - goal) >= 0:
        return "single_fits"
    if not values["both"]:
        return "pair_open"
    return "joint_only" if op * (actual - goal) >= 0 else "none_fit"


def coordinates(row):
    # Distances are between original control measurements only.
    sign = 1 if row["op"] == ">=" else -1
    target = row["target"]
    return tuple(sign * (row["values"][k][0] - target) for k in ARMS[:3])


def advise(row, library):
    """Find up to nine nearby complete controls in the same declared study and protocol."""
    if not library:
        return None
    query = coordinates(row)
    scale = max(abs(v) for v in query) or 1
    tasks = sorted(
        (
            (sum(abs(a - b) for a, b in zip(query, coordinates(case))) / scale, case["id"], case)
            for case in library
            if case["case"] != row["case"]
        ),
        key=lambda t: t[:2],
    )[:9]
    if not tasks:
        return None
    weights = [1 / (1 + d) for d, _, _ in tasks]
    hits = [case["status"] == "joint_only" for _, _, case in tasks]
    return dict(
        wins=sum(hits),
        count=len(hits),
        neighbors=[idx for _, idx, _ in tasks],
        score=round(fsum(w for w, y in zip(weights, hits) if y) / fsum(weights), 5),
        support=[entry for _, _, case in tasks for entry in case["sources"]],
    )


def compare_cases(live):
    challenged = {e["target"] for e in live if e["type"] == "challenge"}
    grouped = defaultdict(list)
    for event in live:
        if event["type"] == "contrast" and event["id"] not in challenged:
            grouped[key(event), event["case"]].append(event)
    library = defaultdict(list)
    rows = []
    for (family, case), events in grouped.items():
        first = events[0]
        ids = [e["id"] for e in events]
        values = {k: sorted({e["value"] for e in events if e["arm"] == k}) for k in ARMS}
        row = dict(zip(FAMILY, family))
        row.update(
            id=case_id(first),
            case=case,
            values=values,
            sources=ids,
            title=first["study"] + " · " + case,
            as_of=max(e["date"] for e in events),
        )
        row["status"] = condition(row)
        row["label"] = KEYS[row["status"]]
        if row["status"] in ("joint_only", "none_fit"):
            library[family].append(row)
        rows.append(row)
    for row in rows:
        if row["status"] == "pair_open":
            row["advice"] = advise(row, library[key(row)])
    rows.sort(
        key=lambda x: (
            x["status"] != "pair_open",
            -(x.get("advice") or {}).get("score", -1),
            x["id"],
        )
    )
    return rows


def changes_in_cases(before, after):
    left = {r["id"]: r for r in before}
    right = {r["id"]: r for r in after}
    changes = []
    for k in sorted(left.keys() | right.keys()):
        a, b = left.get(k, {}), right.get(k, {})
        if a == b:
            continue

        def refs(r):
            return set(r.get("sources", [])) | set((r.get("advice") or {}).get("support", []))

        changes.append(
            dict(
                id=k,
                title=(b or a)["title"],
                before=a.get("status", "absent"),
                after=b.get("status", "absent"),
                support=sorted(refs(b) - refs(a)),
                lost=sorted(refs(a) - refs(b)),
                leads=[],
                retired=[],
            )
        )
    return changes
