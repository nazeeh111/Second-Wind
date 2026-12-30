"""Human-facing screening, blind measurement requests and local receipts."""

from __future__ import annotations

import csv
from fractions import Fraction
from io import StringIO

from .early import Problem, decide
from .panels import read
from .partial import SCALE, interval, lines, read_panel, reply
from .purchases import lower_bounds, priority, readings
from .quality import warnings
from .schema import check, loads
from .screenproof import verify
from .thresholds import readable, threshold

LABELS = {
    "open": "More information needed",
    "already": "The earlier methods already suffice",
    "blocked": "No fixed mixture can pass",
    "reopened": "One fixed mixture passes for all remaining values",
    "limit": "Search limit reached. No decision was proved.",
}


def code_field(table):
    # A method called Panel must still produce unique request headers.
    return "panel_code" if table.methods[-1].lower() == "panel" else "panel"


def request(table, ids):
    """Only case IDs, method name and a binding to the original assignment."""
    s = StringIO()
    out = csv.writer(s, lineterminator="\n")
    out.writerow(["id", table.methods[-1], code_field(table)])
    ticket = table.identity(history=True)
    for i in ids:
        out.writerow([table.rows[i].id, "", ticket])
    return s.getvalue()


def answer(table, text, *, bound=False):
    header, *rows = lines(text)
    if not bound and len(header) == 2:
        return reply(table, text)
    check(
        tuple(header) == ("id", table.methods[-1], code_field(table)),
        "Keep the ID, incoming method name and panel code from the request.",
    )
    ticket = table.identity(history=True)
    check(
        all(code == ticket for _, _, code in rows),
        "The readings belong to another panel.",
    )
    check(len({key for key, _, _ in rows}) == len(rows), "Duplicate response ID.")
    check(
        {key for key, _, _ in rows} <= {r.id for r in table.rows},
        "Response contains an unknown case.",
    )
    return table.update([(key, interval(val)) for key, val, _ in rows if val])


def shares(table, w):
    return [
        {"method": name, "fraction": str(Fraction(k, sum(w)))}
        for name, k in zip(table.methods, w)
        if k
    ]


def screen(table, *, case=None, batch=1, window=True):
    problem = Problem(table)
    d = decide(problem)
    summary = {
        "state": d.state,
        "verdict": LABELS[d.state],
        "cases": len(table.rows),
        "remaining": len(table.open),
        "method": table.methods[-1],
        "panel": table.identity(history=True),
        "warnings": warnings(table),
    }
    if d.state == "limit":
        return summary, None, None
    proof = d.receipt(table)
    if d.prior.kind == "block":
        summary["old_excess_at_least"] = str(problem.lower_gap(d.prior) / SCALE)
    template = None
    if d.state == "open":
        strategy, picks = priority(problem, d, batch)
        if case is not None:
            pos = next((i for i, r in enumerate(table.rows) if r.id == case), None)
            check(pos in table.open, "Select an ID whose estimate is still uncertain.")
            picks = [pos] + [i for i in picks if i != pos][: batch - 1]
            strategy = "selected"
        summary["order"] = strategy
        summary["next"] = [
            {
                "id": table.rows[i].id,
                "group": table.rows[i].group,
                "cost": table.rows[i].cost,
            }
            for i in picks
        ]
        summary["minimum_further_effort"] = lower_bounds(problem, d)
        template = request(table, picks)
        if window:
            q = threshold(problem, picks[0])
            proof["question"] = q
            summary["first_reading"] = {
                "id": q["id"],
                "not_excluded": readable(q["possible"]),
                "guarantees": readable(q["guaranteed"]),
            }
    elif d.state == "blocked":
        summary["excess_at_least"] = str(problem.lower_gap(d.best) / SCALE)
    else:
        summary["recipe"] = shares(
            table, d.prior.weights if d.state == "already" else d.worst.weights
        )
        summary["groups"] = [
            {
                "group": r["group"],
                "size": r["size"],
                "worst_mean": str(Fraction(r["loss"]) / (r["size"] * SCALE)),
                "limit": str(Fraction(r["allowance"]) / (r["size"] * SCALE)),
            }
            for r in readings(problem, d)
        ]
    check(verify(table, proof) == d.state, "Independent verification failed.")
    return summary, proof, template


def add_commands(sub):
    q = sub.add_parser(
        "screen",
        help="Find the next decisive reading on a partially observed new method",
    )
    from pathlib import Path

    q.add_argument("file", type=Path)
    q.add_argument(
        "--later",
        type=Path,
        help="Test the frozen shares on new IDs alongside single methods and equal shares",
    )
    q.add_argument("--case", help="Compute the decision ranges for this case")
    q.add_argument(
        "--design",
        action="store_true",
        help="Price both outcomes over every single and paired request with finite ranges",
    )
    q.add_argument(
        "--goal",
        choices=("reopen", "rule_out"),
        help="Which design to export with --ask",
    )
    q.add_argument(
        "--pair",
        nargs=2,
        metavar=("X", "Y"),
        help="Map the joint outcomes of two bounded cases. A request will include both.",
    )
    q.add_argument(
        "--batch", type=int, default=1, help="Include this many rows in a blind request"
    )
    q.add_argument(
        "--answers",
        type=Path,
        action="append",
        default=[],
        help="Add a response CSV by case ID. Repeatable.",
    )
    q.add_argument(
        "--ask", type=Path, help="Write a new CSV request with no labels or thresholds"
    )
    q.add_argument(
        "--save",
        type=Path,
        help="Write a new complete working snapshot, including private rows",
    )
    q.add_argument(
        "--proof",
        type=Path,
        help="Write a machine-checkable proof, excluding raw readings",
    )
    q.add_argument(
        "--verify",
        type=Path,
        help="Check an existing proof against this table without optimization",
    )
    q.add_argument(
        "--skip-window",
        action="store_true",
        help="Skip only the optional next-value analysis",
    )


def run(a):
    import json

    table = read_panel(read(a.file))
    for source in a.answers:
        table = answer(table, read(source))

    def compare(receipt):
        from .followthrough import assess

        check(
            receipt and not a.pair and not a.design,
            "Only a passing single-table recipe can be used for a follow-up.",
        )
        return assess(table, receipt, read_panel(read(a.later)))

    if a.verify:
        from .designproof import FORMAT as DESIGN
        from .designproof import verify_design
        from .regionproof import FORMAT, verify_region

        check(
            not any(
                (
                    a.save,
                    a.proof,
                    a.ask,
                    a.case,
                    a.pair,
                    a.design,
                    a.goal,
                    a.skip_window,
                    a.batch != 1,
                )
            ),
            "Check a receipt separately from generating one.",
        )
        doc = loads(read(a.verify))
        if a.later:
            return {
                "verified": verify(table, doc),
                "input": table.identity(),
                "later": compare(doc),
            }
        if isinstance(doc, dict) and doc.get("format") == DESIGN:
            prices = verify_design(table, doc)
            return {"verified": "open", "input": table.identity(), "design": prices}
        if isinstance(doc, dict) and doc.get("format") == FORMAT:
            state = verify_region(table, doc)
            return {"verified": state, "input": table.identity(), "map": doc["ids"]}
        return {"verified": verify(table, doc), "input": table.identity()}
    check(
        not a.goal or (a.design and a.ask), "Use a design goal with --design and --ask."
    )
    if a.design:
        from .design import design

        check(
            not a.case and not a.pair and a.batch == 1 and not a.skip_window,
            "The design compares all one- and two-case requests.",
        )
        check(
            not a.ask or a.goal,
            "Select --goal reopen or --goal rule_out to export the chosen design.",
        )
        prices, receipt = design(table)
        summary = {"state": "open", "design": prices, "warnings": warnings(table)}
        template = None
        if a.ask:
            offered = prices[a.goal].get("cases")
            check(offered, "No example found for that outcome. No request was written.")
            positions = {r.id: i for i, r in enumerate(table.rows)}
            template = request(table, [positions[key] for key in offered])
    elif a.pair:
        from .regionproof import axes
        from .regions import region, report

        check(
            not a.case and not a.skip_window and a.batch == 1,
            "Use --pair by itself to choose both cases.",
        )
        picks = axes(table, a.pair)
        summary, initial, _ = screen(table, case=a.pair[0], batch=2, window=False)
        check(summary["state"] == "open", "A map requires an open decision.")
        receipt = region(table, a.pair, initial=initial)
        summary["next"] = [
            {"id": r.id, "group": r.group, "cost": r.cost}
            for r in (table.rows[i] for i in picks)
        ]
        summary["order"] = "selected"
        summary["map"] = report(table, receipt) if receipt else {"kind": "limit"}
        template = request(table, picks)
    else:
        summary, receipt, template = screen(
            table, case=a.case, batch=a.batch, window=not a.skip_window
        )
    if a.later:
        summary["later"] = compare(receipt)
    files = []
    if a.ask:
        check(template, "There is no unmeasured question. No request was written.")
        files.append((a.ask, template))
    if a.proof:
        check(receipt, "An unfinished search has no proof.")
        payload = json.dumps(receipt, separators=(",", ":")) + "\n"
        check(
            len(payload.encode()) <= 8000000,
            "This certificate exceeds the portable file limit.",
        )
        files.append((a.proof, payload))
    if a.save:
        files.append((a.save, table.csv()))
    check(
        len({p.resolve() for p, _ in files}) == len(files),
        "Choose different output files.",
    )
    for path, _ in files:
        check(
            not path.exists() and not path.is_symlink() and path.parent.is_dir(),
            "Choose a new path in an existing folder for each output.",
        )
    for path, body in files:
        with path.open("x", encoding="utf8", newline="") as dest:
            dest.write(body)
        check(
            path.read_text(encoding="utf8") == body,
            "Output differs from the intended file.",
        )
    return summary
