"""Validate all representation controls against their actual packet words and output rows."""

import csv
import json
from collections import defaultdict
from math import ceil, gcd

from secondwind.triage import MISSING, signature

from .external import inputs
from .followup import OUTPUT, confirmation


def run():
    words = {(s, c, i): [w, alt] for s, c, i, w, alt in inputs()}
    for site, c, i, w in confirmation():
        if MISSING in w:
            alt = tuple(v // 100 if c == "CO" and v != MISSING else v for v in w)
            words["normalized", site + "-" + c, i] = [w, alt]
    m = json.loads((OUTPUT / "external.json").read_text())
    records = defaultdict(list)
    pairs = defaultdict(dict)
    with (OUTPUT / "external.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            key = r["split"], r["channel"], int(r["index"])
            arm = int(r["arm"])
            if key not in words or arm in pairs[key]:
                raise ValueError("Undeclared or repeated comparison")
            pairs[key][arm] = r["eligible"] == "True"
            if r["eligible"] == "False":
                continue
            current = words[key][arm]
            if signature(current) != r["signature"] or int(r["old"]) <= 96:
                raise ValueError("Unexpected source or eligibility")
            divisor = gcd(*(x for x in current if x != MISSING))
            row = dict(
                divisor=divisor,
                interaction=float(r["interaction"]),
                repair=float(r["repair"]),
                first=int(r["always"]) <= 96,
                signature=r["signature"],
            )
            a, b, ab = map(int, [r["position"], r["scale"], r["joint"]])
            row.update(needed=ab <= 96 < min(a, b), position=a <= 96, scale=b <= 96, both=ab <= 96)
            if divisor <= 1 and a != ab:
                raise ValueError("Inert transformation changed the optimum.")
            records[key[0], arm].append(row)
    if set(pairs) != set(words) or not all(len(v) == 2 for v in pairs.values()):
        raise ValueError("Missing comparisons")
    counts = {}
    for split, cohort in m.items():
        if cohort["gaps"] != sum(k[0] == split for k in words):
            raise ValueError("Wrong gap count")
        if cohort["shared"] != sum(k[0] == split and all(v.values()) for k, v in pairs.items()):
            raise ValueError("Wrong paired scope")
        for j, mode in enumerate(("original", "changed")):
            r = cohort[mode]
            group = records[split, j]
            eligible = len(group)
            if eligible != r["n"]:
                raise ValueError("Wrong eligible count")
            for field, actual in (
                ("joint_only", "needed"),
                ("positions", "position"),
                ("both", "both"),
                ("scale", "scale"),
                ("repairable", "first"),
            ):
                if sum(a[actual] for a in group) != r[field]:
                    raise ValueError("Comparison mismatch")
            for task in ("repair", "interaction"):
                picks = sorted(group, key=lambda a: (-a[task], a["signature"]))[
                    : ceil(0.1 * eligible)
                ]
                if sum(a["needed"] for a in picks) != r[task + "_picks"]["interactions"]:
                    raise ValueError("Wrong interaction count")
            counts[split + "." + mode] = dict(
                eligible=eligible,
                active_scale=sum(a["divisor"] > 1 for a in group),
                no_scale=sum(a["divisor"] <= 1 for a in group),
            )
    print(counts)
    (OUTPUT / "units-audit.json").write_text(json.dumps(counts, indent=2) + "\n")


if __name__ == "__main__":
    run()
