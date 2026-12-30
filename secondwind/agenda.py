"""Compare a measurement once, then test its reach across every eligible project.

Use the same planner for the baseline, for each single reading and for each pair.
The ranking has no access to the paper finder or an inferred probability of success.
"""

from collections import defaultdict
from decimal import Decimal
from itertools import combinations

from .planner import Index, Search, active_at
from .questions import proposals
from .schema import UNITS

MAX_CANDIDATES = 16
MAX_PROJECTS = 80
MAX_TESTS = 3200


def identity(offer, system):
    """Two spellings of the same physical boundary consume one slot."""
    dimension, scale = UNITS.get(offer["unit"], ("exact:" + offer["unit"], Decimal(1)))
    return (
        offer["metric"],
        dimension,
        scale * Decimal(str(offer["value"])),
        tuple(sorted(offer.get("where", {}).items())),
        system or "",
    )


def exercise(events, as_of=None):
    live = active_at(events, as_of)
    index = Index(live)
    projects = []
    readings = {}
    owners = defaultdict(set)
    bounded = False
    for item in live:
        if (
            item["type"] != "idea"
            or "packet" in item
            or "photometry" in item
            or item.get("source", "").startswith("Local panel · ")
            or item["id"] in index.challenges
        ):
            continue
        report = Search(index, item).run()
        if report["bounded"]:
            bounded = True
            continue
        if report["status"] not in ("waiting", "partial"):
            continue
        if len(projects) >= MAX_PROJECTS:
            bounded = True
            break
        projects.append(item)
        for option in proposals(index, report):
            for part in option["measure"]:
                offer = {k: v for k, v in part["need"].items() if k not in ("op", "same")}
                device = part["system"]
                k = identity(offer, device)
                if k not in readings:
                    readings[k] = {"fact": offer, "system": device}
                owners[k].add(item["id"])
    keys = sorted(readings, key=lambda k: (-len(owners[k]), k))
    bounded |= len(keys) > MAX_CANDIDATES
    menu = [readings[k] for k in keys[:MAX_CANDIDATES]]
    virtual = [
        dict(
            id=f"ask/{j}", type="evidence", offers=[m["fact"]], system=m["system"] or "ask/system"
        )
        for j, m in enumerate(menu)
    ]
    trials = 0
    singleton = {}
    options = []
    for size in (1, 2):
        for selected in combinations(range(len(menu)), size):
            if trials + len(projects) > MAX_TESTS:
                bounded = True
                break
            if size == 2:
                a, b = selected
                # Two incompatible values of one quantity on the same setup do
                # not define a joint successful experiment.
                ident_a, ident_b = keys[a], keys[b]
                if ident_a[:2] == ident_b[:2] and ident_a[3:] == ident_b[3:]:
                    continue
            extra = [virtual[j] for j in selected]
            # Explicitly shared only within this hypothetical experiment. A known
            # device can never be merged with a different or unnamed one.
            test = Index(live + extra)
            targets = set()
            proofs = []
            unknown = set()
            for item in projects:
                trials += 1
                result = Search(test, item, limit=2400).run()
                if result["bounded"]:
                    unknown.add(item["id"])
                    bounded = True
                    continue
                path = next(
                    (
                        p
                        for p in result["plans"]
                        if p["standing"] == "testable"
                        and set(p["ids"]).intersection(x["id"] for x in extra)
                    ),
                    None,
                )
                if not path:
                    continue
                used = [j for j in selected if virtual[j]["id"] in path["ids"]]
                prior = [k for k in path["ids"] if not k.startswith("ask/")]
                targets.add(item["id"])
                proofs.append(
                    {
                        "id": item["id"],
                        "title": item["title"],
                        "route": path["route"],
                        "existing": prior,
                        "uses": used,
                    }
                )
            both = set()
            if size == 1:
                singleton[selected[0]] = (targets, unknown)
            else:
                left, missing_a = singleton[a]
                right, missing_b = singleton[b]
                both = targets - left - right - missing_a - missing_b
                # Do not promote redundant pairs or charge two slots for a result
                # that can be obtained by one of the two readings on its own.
                if not both and (targets <= left or targets <= right):
                    continue
            if targets:
                options.append(
                    dict(
                        readings=list(selected),
                        projects=proofs,
                        count=len(targets),
                        only_together=sorted(both),
                    )
                )
    options.sort(
        key=lambda x: (-x["count"], len(x["readings"]), -len(x["only_together"]), x["readings"])
    )
    # A second reading must add at least one project to beat a single reading.
    return dict(
        eligible=len(projects),
        candidates=len(keys),
        checks=trials,
        bounded=bounded,
        readings=menu,
        options=options,
        scope="Hypothetical boundary readings. These may permit testing. No observations have been saved.",
    )
