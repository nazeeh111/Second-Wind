"""What observation would actually open a route? Test the intervention, not the wording."""

from decimal import Decimal
from itertools import combinations

from .planner import Index, Search
from .schema import UNITS, compare, routes


def distance(need, value):
    """Worst edge of the measured interval in the target unit, or no valid comparison."""
    if compare(need, value) not in ("uncertain", "miss"):
        return None
    low, high = value["value"] if isinstance(value["value"], list) else [value["value"]] * 2
    factor = Decimal(1)
    if value["unit"] != need["unit"]:
        factor = UNITS[value["unit"]][1] / UNITS[need["unit"]][1]
    lo = Decimal(str(low)) * factor - Decimal(str(need["value"]))
    hi = Decimal(str(high)) * factor - Decimal(str(need["value"]))
    d = {"<=": hi, ">=": -lo, "=": max(abs(lo), abs(hi))}[need["op"]]
    return float(d)


def near_misses(index, goal, need, system=None):
    best = []
    for record, result, value in index.candidates(need):
        if record["id"] == goal["id"] or result not in ("uncertain", "miss"):
            continue
        if system and record.get("system", record["id"]) != system:
            continue
        d = distance(need, value)
        if d is not None:
            best.append(dict(id=record["id"], observed=value, gap=d, reason=result))
    return sorted(best, key=lambda row: (row["gap"], row["id"]))[:2]


def proposals(index, result, limit=32):
    """Enumerate direct and prerequisite observations. Never commit speculative records.

    A certificate is returned only if a full rerun using artificial measurements at their
    stated boundaries opens a grounded route and no smaller tested subset did. One virtual
    record represents one measurement. This is bounded and does not establish feasibility.
    """
    if result["status"] not in ("waiting", "partial") or result["bounded"]:
        return []
    idea = result["idea"]
    partial = result.get("partial") or {"proof": [], "gaps": []}
    groups = {}
    for edge in partial["proof"]:
        same = edge["need"].get("same")
        key = edge["id"]
        if same:
            groups[edge["owner"], same] = index.by_id[key].get("system", key)
    items = []

    def add(owner, n):
        system = groups.get((owner, n.get("same"))) if n.get("same") else None
        obj = dict(owner=owner, need=n, system=system)
        if obj not in items and len(items) < 14:
            items.append(obj)

    for issue in result["issues"]:
        if issue["owner"] != idea["id"] and issue["reason"] != "cycle":
            add(issue["owner"], issue["need"])
    for n in partial["gaps"]:
        add(idea["id"], n)
    for route in routes(idea):
        for n in route:
            add(idea["id"], n)
    if not items:
        return []
    records = list(index.by_id.values())
    wins = []
    checks = 0
    out = []
    for length in (1, 2):
        for choice in combinations(range(len(items)), length):
            if checks >= limit or len(out) >= 5:
                return out
            if any(subset.issubset(choice) for subset in wins):
                continue
            injected = []
            for i in choice:
                obj = items[i]
                n = obj["need"]
                # A novel observation is simulated on the system required by the visible path.
                # An explicitly known device cannot silently be replaced by a different one.
                system = obj["system"]
                if not system and n.get("same"):
                    system = f"hypothetical/{obj['owner']}/{n['same']}"
                virtual = dict(
                    type="evidence",
                    id=f"whatif/{i}",
                    offers=[{k: v for k, v in n.items() if k not in ("op", "same")}],
                )
                if system:
                    virtual["system"] = system
                injected.append(virtual)
            checks += 1
            imaginary = Index(records + injected)
            check = Search(imaginary, idea, limit=2000).run()
            if check["bounded"]:
                continue
            keys = {e["id"] for e in injected}
            plan = next(
                (
                    p
                    for p in check["plans"]
                    if keys.issubset(p["ids"]) and p["standing"] == "testable"
                ),
                None,
            )
            if not plan:
                continue
            wins.append(set(choice))
            details = []
            for i in choice:
                obj = items[i]
                details.append(
                    dict(**obj, nearest=near_misses(index, idea, obj["need"], obj["system"]))
                )
            out.append(
                dict(measure=details, existing=sorted(set(plan["ids"]) - keys), route=plan["route"])
            )
    return out
