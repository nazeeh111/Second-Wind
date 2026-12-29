"""Small local importers for research group handoffs. No object hooks or executable metadata."""

import csv
import re
from io import StringIO

from .schema import check, validate

COMPARISONS = {"≤": "<=", "≥": ">=", "=": "=", "<=": "<=", ">=": ">="}
NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
MEASURE = re.compile(
    r"(?P<metric>[a-z0-9_.:-]+)\s*(?P<op><=|>=|=|≤|≥)\s*"
    r"(?P<lo>" + NUMBER + r")(?:\.\.(?P<hi>" + NUMBER + r"))?\s+"
    r"(?P<unit>[^\s|]{1,32})(?P<meta>.*)"
)


def parse_number(raw):
    n = float(raw)
    return int(n) if n.is_integer() and abs(n) < 1e18 else n


def read_measure(line, target):
    match = MEASURE.fullmatch(line.strip())
    check(match is not None, "Use 'metric <= 10 ms' for targets or 'metric = 9 ms' for readings.")
    value = parse_number(match["lo"])
    qty = dict(metric=match["metric"], unit=match["unit"], value=value)
    if target:
        check(not match["hi"], "Targets have a single boundary.")
        qty["op"] = COMPARISONS[match["op"]]
    else:
        check(match["op"] == "=", "Use = for measurements. Use 3..4 to record an interval.")
        if match["hi"]:
            qty["value"] = [value, parse_number(match["hi"])]
    meta = match["meta"].strip()
    if meta:
        check(meta.startswith("|"), "Separate conditions with |.")
        for item in meta[1:].split("|"):
            name, sep, val = item.strip().partition("=")
            name, val = name.strip(), val.strip()
            check(sep and name and val, "Conditions have the form path=full.")
            if name == "same" and target:
                check("same" not in qty, "Duplicate group.")
                qty["same"] = val
            else:
                where = qty.setdefault("where", {})
                check(name not in where, "Duplicate condition.")
                where[name] = val
    return qty


def notebook_markdown(raw):
    """Portable, explicit headings. No heuristic claim promotion."""
    sections = {}
    key = None
    title = None
    for line in raw.splitlines():
        if line.startswith("# "):
            check(title is None and not sections, "Use one initial project title.")
            title = line[2:].strip()
        elif line.startswith("## "):
            key = line[3:].strip().casefold()
            check(key not in sections, "Duplicate section " + key)
            sections[key] = []
        elif key:
            sections[key].append(line)
        else:
            check(not line.strip(), "Start with # Title, then ## Record.")
    item = {"title": title, "type": "idea"}
    permitted = {"id", "field", "kind", "date", "source", "system", "excludes"}
    for line in sections.pop("record", []):
        if not line.strip():
            continue
        name, sep, text = line.strip().removeprefix("- ").partition("=")
        name = name.strip().casefold()
        check(sep and name in permitted and name not in item, "Unknown or repeated record field.")
        item[name] = [x.strip() for x in text.split(",")] if name == "excludes" else text.strip()
    simple = {"observation", "cause", "rival", "test"}
    measures = {"needs", "accept", "requires", "salvage"}
    for key, lines in sections.items():
        if key in simple:
            content = "\n".join(lines).strip()
            if content:
                item[key] = content
        elif key in measures or key.startswith("route "):
            values = [
                read_measure(t.strip().removeprefix("- "), key != "salvage")
                for t in lines
                if t.strip()
            ]
            if key.startswith("route "):
                item.setdefault("alternatives", []).append(values)
            else:
                item[key] = values
        else:
            raise ValueError("Unrecognized section " + key)
    return [validate(item)]


def lab_table(raw):
    """One experiment per row. Multiple results for the same device can share a system ID."""
    reader = csv.DictReader(StringIO(raw, newline=""))
    required = {
        "id",
        "date",
        "title",
        "field",
        "text",
        "source",
        "grade",
        "metric",
        "value",
        "unit",
    }
    header = reader.fieldnames or []
    check(
        required <= set(header)
        and len(header) == len(set(header))
        and not set(header) - required - {"system", "conditions", "until", "upper"},
        "Use the laboratory CSV headings in examples/measurements.csv.",
    )
    out = []
    for n, d in enumerate(reader, 2):
        try:
            check(None not in d and None not in d.values(), "Unexpected column count.")
            d = {k: v.strip() for k, v in d.items()}
            event = {k: d[k] for k in ("id", "date", "title", "field", "text", "source", "grade")}
            event["type"] = "evidence"
            for k in ("system", "until"):
                if d.get(k):
                    event[k] = d[k]
            if d["grade"] != "lead":
                val = d["value"] + (".." + d["upper"] if d.get("upper") else "")
                conditions = " | " + d["conditions"] if d.get("conditions") else ""
                event["offers"] = [
                    read_measure(d["metric"] + " = " + val + " " + d["unit"] + conditions, False)
                ]
            else:
                check(
                    not any(d.get(k) for k in ("metric", "value", "upper", "unit", "conditions")),
                    "A lead cannot supply evidence.",
                )
            out.append(validate(event))
        except ValueError as exc:
            raise ValueError(f"CSV row {n} failed. {exc}") from exc
    check(out, "The table is empty.")
    return out


def ris(raw, make_lead):
    """Zotero and other RIS exports. Only read bibliographic strings, never local file paths."""
    records = []
    row = {}
    last = None
    for line in raw.splitlines():
        m = re.match(r"^([A-Z0-9]{2})  -\s?(.*)$", line)
        if m:
            tag, text = m.groups()
            last = tag
            if tag == "ER":

                def first(*tags):
                    return next((row[k] for k in tags if row.get(k)), None)

                title = first("TI", "T1", "CT")
                check(title, "RIS entry missing title.")
                doi = first("DO")
                link = first("UR", "L2")
                url = (
                    "https://doi.org/" + doi
                    if doi and doi.startswith("10.")
                    else link
                    if link and link.startswith(("https://", "http://"))
                    else title
                )
                value = first("DA", "Y1", "PY")
                # Precision matters. A year alone is not evidence of January availability.
                when = (
                    value[:10].replace("/", "-")
                    if value and re.match(r"^\d{4}[-/]\d{2}[-/]\d{2}", value)
                    else None
                )
                records.append(
                    make_lead(
                        title,
                        first("AB", "N2") or title,
                        url,
                        first("JO", "JF", "T2") or "Literature",
                        when,
                    )
                )
                last = None
                row = {}
            elif tag == "TY":
                check(not row, "RIS record missing ER end marker.")
                row[tag] = text
            elif tag in {
                "TI",
                "T1",
                "CT",
                "AB",
                "N2",
                "DO",
                "UR",
                "L2",
                "JO",
                "JF",
                "T2",
                "DA",
                "Y1",
                "PY",
            }:
                row.setdefault(tag, text.strip())
        elif line.strip() and last in row:
            row[last] += " " + line.strip()
    check(records and not row, "No complete RIS records or missing ER marker.")
    return records
