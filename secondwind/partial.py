"""A frozen evaluation panel with one incoming method and named cases.

Inputs are integer millionths. The last column can be unobserved, bounded or
known. All other estimates, the observations and the rule stay fixed.
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from io import StringIO

from .journal import canonical
from .panels import LIMIT, SCALE, micro
from .schema import check

# The short labels can also appear in a CSV request. No spreadsheet formulas.
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._:+/()%-]{0,95}")
RESERVED = {
    "id",
    "group",
    "observed",
    "target",
    "actual",
    "reference",
    "budget",
    "cost",
    "case",
    "outcome",
}
MAX_ROWS = 20000
MAX_VALUE = 10**18


def plain(x):
    return ("-" if x < 0 else "") + (f"{abs(x) // SCALE}.{abs(x) % SCALE:06d}").rstrip(
        "0"
    ).rstrip(".")


def label(text):
    check(
        isinstance(text, str) and text == text.strip() and LABEL.fullmatch(text),
        "Use short names starting with a letter or digit. Avoid formulas and commas.",
    )


def interval(s):
    s = s.strip()
    if s.casefold() in ("", "?", "na", "n/a"):
        return None
    pair = s.split("..")
    check(
        len(pair) <= 2 and all(v.strip() for v in pair),
        "Write a reading, ? or a range like 2..4.",
    )
    values = tuple(micro(v.strip()) for v in pair)
    check(values[0] <= values[-1], "The lower reading must come first.")
    return values[0], values[-1]


@dataclass(frozen=True)
class Row:
    id: str
    group: str
    observed: int
    target: int
    old: tuple[int, ...]
    trial: tuple[int, int] | None
    cost: int = 1

    @property
    def fixed(self):
        return self.trial is not None and self.trial[0] == self.trial[1]

    def allowance(self, mode):
        return self.target if mode == "budget" else abs(self.target - self.observed)

    def text(self):
        if self.trial is None:
            return "?"
        return plain(self.trial[0]) if self.fixed else "..".join(map(plain, self.trial))


@dataclass(frozen=True)
class Panel:
    methods: tuple[str, ...]
    target: str
    rows: tuple[Row, ...]

    def __post_init__(self):
        check(2 <= len(self.methods) <= 12, "Use one to eleven previous methods and one arrival.")
        check(self.target in ("reference", "budget"), "Choose reference or budget.")
        for name in self.methods:
            label(name)
        keys = {s.lower() for s in self.methods}
        check(
            len(keys) == len(self.methods) and not keys & RESERVED,
            "Use distinct method names different from the input fields.",
        )
        check(1 <= len(self.rows) <= MAX_ROWS, "Use one to 20,000 observations.")
        seen = set()
        groups = set()
        for row in self.rows:
            label(row.id)
            label(row.group)
            check(row.id not in seen, f"Duplicate case ID {row.id}.")
            seen.add(row.id)
            groups.add(row.group)
            check(
                type(row.cost) is int and 1 <= row.cost <= 1000000,
                "Cost must be a positive integer up to one million.",
            )
            check(len(row.old) == len(self.methods) - 1, "Supply every earlier estimate.")
            check(
                row.trial is None or len(row.trial) == 2 and row.trial[0] <= row.trial[1],
                "Invalid incoming range.",
            )
            check(
                all(
                    type(x) is int and abs(x) < MAX_VALUE
                    for x in (row.observed, row.target, *row.old, *(row.trial or ()))
                ),
                "Use integer millionths inside the supported range.",
            )
            check(row.allowance(self.target) >= 0, "Mean error budgets must be nonnegative.")
        check(len(groups) <= 24, "Use at most 24 groups.")

    @property
    def open(self):
        return tuple(i for i, row in enumerate(self.rows) if not row.fixed)

    def groups(self):
        members = defaultdict(list)
        for i, row in enumerate(self.rows):
            members[row.group].append(i)
        return tuple(
            (key, tuple(ids), sum(self.rows[i].allowance(self.target) for i in ids))
            for key, ids in members.items()
        )

    def identity(self, *, history=False):
        # Content identity does not depend on input quoting or line endings.
        items = [
            [r.id, r.group, r.observed, r.target, r.cost, *r.old, None if history else r.trial]
            for r in self.rows
        ]
        return hashlib.sha256(canonical([self.methods, self.target, items]).encode()).hexdigest()

    def update(self, answers):
        ids = {row.id: i for i, row in enumerate(self.rows)}
        check(answers, "Supply at least one reading.")
        changed = list(self.rows)
        seen = set()
        for key, value in answers:
            check(
                key in ids and key not in seen,
                "Each returned ID must occur once and belong to the request.",
            )
            seen.add(key)
            i = ids[key]
            row = self.rows[i]
            check(
                value is not None and len(value) == 2 and value[0] <= value[1],
                "Supply a value or a narrower interval.",
            )
            check(
                row.trial is None or row.trial[0] <= value[0] <= value[1] <= row.trial[1],
                f"Reading for {key} contradicts the earlier range. Correct the source before continuing.",
            )
            changed[i] = replace(row, trial=tuple(value))
        return replace(self, rows=tuple(changed))

    def csv(self):
        out = StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["id", "group", "observed", self.target, "cost", *self.methods])
        for r in self.rows:
            w.writerow(
                [
                    r.id,
                    r.group,
                    plain(r.observed),
                    plain(r.target),
                    r.cost,
                    *map(plain, r.old),
                    r.text(),
                ]
            )
        return out.getvalue()


def lines(data):
    check(
        isinstance(data, str) and 0 < len(data.encode()) <= LIMIT,
        "Use a nonempty UTF-8 table up to 8 MB.",
    )
    source = data.removeprefix("\ufeff").strip("\r\n")
    check(source, "Supply a header and readings.")
    header = source.splitlines()[0]
    separator = "\t" if "\t" in header else ";" if ";" in header and "," not in header else ","
    try:
        records = csv.reader(StringIO(source, newline=""), delimiter=separator, strict=True)
        values = []
        for i, line in enumerate(records):
            check(len(line) <= 24 and i <= MAX_ROWS, "Use fewer columns or rows.")
            check(
                line and all("\n" not in v and "\r" not in v for v in line),
                "Use one record per line.",
            )
            check(
                not values or len(line) == len(values[0]),
                f"Row {i + 1} has a different column count.",
            )
            values.append(tuple(x.strip() for x in line))
    except csv.Error as e:
        raise ValueError("Check the table quoting and separators.") from e
    check(len(values) > 1, "Include at least one row after the header.")
    keys = [s.lower() for s in values[0]]
    check(len(set(keys)) == len(keys), "Duplicate columns. Give each method its own name.")
    return values


def read_panel(text):
    header, *body = lines(text)
    aliases = {"case": "id", "target": "observed", "actual": "observed", "outcome": "observed"}
    fields = [aliases.get(s.lower(), s.lower()) for s in header]
    check(len(set(fields)) == len(fields), "Two columns represent the same field.")
    check(
        {"id", "observed"} <= set(fields) and len({"reference", "budget"} & set(fields)) == 1,
        "Include id, observed and one of budget or reference.",
    )
    goal = "budget" if "budget" in fields else "reference"
    methods = [i for i, k in enumerate(fields) if k not in RESERVED]
    check(
        len(methods) >= 2,
        "Keep earlier methods first, then add the new method as the last column.",
    )
    rows = []
    for n, line in enumerate(body, 2):
        d = dict(zip(fields, line, strict=True))
        try:
            check(
                re.fullmatch(r"[0-9]{1,7}", d.get("cost", "1")),
                "Cost must be a positive whole number.",
            )
            prior = tuple(micro(line[i]) for i in methods[:-1])
            incoming = interval(line[methods[-1]])
            rows.append(
                Row(
                    d["id"],
                    d.get("group", "All"),
                    micro(d["observed"]),
                    micro(d[goal]),
                    prior,
                    incoming,
                    int(d.get("cost", 1)),
                )
            )
        except ValueError as exc:
            raise ValueError(
                f"Row {n}. {exc} Only the incoming method can be incomplete."
            ) from exc
    return Panel(tuple(header[i] for i in methods), goal, tuple(rows))


def reply(table, text):
    header, *body = lines(text)
    check(
        len(header) == 2 and header[0].lower() == "id" and header[1] == table.methods[-1],
        f"Return two columns, id and {table.methods[-1]}.",
    )
    return table.update([(key, interval(val)) for key, val in body])
