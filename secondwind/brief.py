"""Write a single project as plain Markdown with its currently supported evidence."""

import re
from urllib.parse import urlsplit

from .schema import routes

STATE = {
    "noted": "Watching for new leads",
    "waiting": "Waiting for evidence",
    "partial": "Some requirements are supported",
    "testable": "Ready to test",
    "failed": "The tested route failed",
    "passed": "A recorded trial met the declared targets",
    "disputed": "Review conflicting evidence",
    "incomplete": "The search was incomplete",
}


def plain(text):
    # Keep data from a supplied note out of headings, HTML, embeds and task markup.
    text = " ".join(str(text).split())
    return re.sub(r"([\\\x60*_\[\]#|!~<>$])", r"\\\1", text)


def citation(value):
    if not value:
        return ""
    try:
        u = urlsplit(value)
        if (
            u.scheme in ("https", "http")
            and u.netloc
            and u.username is None
            and not re.search(r'[<>\s\\"]', value)
        ):
            return "[View source](<" + value + ">)"
    except ValueError:
        pass
    return plain(value)


def reading(m):
    x = m["value"]
    v = " to ".join(map(str, x)) if isinstance(x, list) else str(x)
    op = {"<=": "at most ", ">=": "at least ", "=": "equal to "}.get(m.get("op"), "")
    title = m["metric"].replace("_", " ")
    context = [f"{k}={v}" for k, v in sorted(m.get("where", {}).items())]
    if m.get("same"):
        context.append("same " + m["same"])
    return plain(
        f"{title} {op}{v} {m['unit']}" + (" · " + ", ".join(context) if context else "")
    )


def render(snapshot, key):
    report = next((r for r in snapshot["ideas"] if r["idea"]["id"] == key), None)
    if not report:
        raise ValueError("Choose an active project in the selected view.")
    events = {r["record"]["id"]: r["record"] for r in snapshot["history"]}
    idea = report["idea"]
    status = STATE[report["status"]]
    if "photometry" in idea:
        if report["status"] == "passed":
            status = "Candidate for review. This screen cannot confirm a planet."
        elif report["status"] == "failed":
            status = "The transit screen missed the preset threshold."
    parts = [
        "# " + plain(idea["title"]),
        f"Second Wind · {plain(idea['field'])} · Record {snapshot['revision']} · Through {snapshot['as_of']}",
        "**" + status + "**",
        "## What stopped the project",
        plain(idea["observation"]),
    ]
    if report.get("screen_id"):
        attachment = events[report["screen_id"]]
        screen = attachment["screen"]
        parts.extend(
            [
                "## Latest measurement check",
                plain(attachment["text"]),
                "The decision applies to the recorded cases and limits. "
                "A blend still needs testing on independent data.",
                "Saved input fingerprint  \n" + plain(screen["proof"]["input"]),
            ]
        )
    if report.get("replications"):
        parts.append("## Checks on different cases")
        for entry in report["replications"]:
            label="Current recipe" if entry["current"] else "Earlier recipe"
            item=events[entry["id"]]
            parts.append(label+" · "+plain(item["date"])+" · "+plain(item["text"]))
    if idea.get("source"):
        parts.append(citation(idea["source"]))
    if idea.get("origin"):
        parts.append(
            "Drafted from "
            + plain(idea["origin"])
            + " · Source "
            + plain(report["origin_state"])
            + ". A source passage is a lead. Check the original before relying on it."
        )
    if "photometry" in idea and report.get("timing_outcomes"):
        parts.append(
            "**The decision depends on the timing source.** The original trial history is preserved."
        )
        for change in report["timing_outcomes"]:
            labels = {
                "pass": "candidate for review",
                "fail": "below threshold",
                "uncertain": "too little coverage",
            }
            parts.append(
                "### "
                + plain(change["planet"])
                + "\n\n"
                + "\n".join(
                    "- "
                    + r["date"]
                    + " · "
                    + plain(r["id"])
                    + " · "
                    + labels[r["verdict"]]
                    for r in change["results"]
                )
            )
    for name, label in [
        ("cause", "Proposed explanation"),
        ("rival", "Competing explanation"),
        ("test", "Deciding test"),
    ]:
        if idea.get(name):
            parts.append("**" + label + "**  \n" + plain(idea[name]))
    if idea.get("salvage"):
        parts.extend(
            [
                "## Reusable measurements",
                "\n".join("- " + reading(m) for m in idea["salvage"]),
            ]
        )
    route_list = routes(idea)
    for i, rule in enumerate(route_list, 1):
        if rule:
            parts.append(
                "## Requirements"
                if len(route_list) == 1
                else f"## Requirements for route {i}"
            )
            parts.append("\n".join("- " + reading(m) for m in rule))
    if idea.get("accept"):
        parts.extend(
            ["## Trial targets", "\n".join("- " + reading(m) for m in idea["accept"])]
        )
    for check in report.get("timing_checks", []):
        parts.append(
            f"The two timings {plain(check['first'])} and {plain(check['second'])} disagree by "
            f"{abs(check['offset_hours']):.2f} hours at the earlier reference date. Check the sources."
        )
    if report["bounded"] or len(report["plans"]) < report["plan_count"]:
        parts.append("**Partial display. Additional support paths may exist.**")
    choices = report["plans"] or ([report["partial"]] if report.get("partial") else [])
    for j, plan in enumerate(choices, 1):
        name = STATE.get(plan.get("standing", "partial"), "Review required")
        if "photometry" in idea and plan.get("standing") == "passed":
            name = "Screen flagged a candidate"
        line = "## Evidence" if len(choices) == 1 else f"## Evidence path {j}"
        parts.append(line + " · " + name if plan.get("standing") else line)
        if plan.get("gaps"):
            parts.append(
                "Still missing\n\n" + "\n".join("- " + reading(m) for m in plan["gaps"])
            )
        for item in plan["ids"]:
            record = events[item]
            facts = [
                reading(edge["offer"]) for edge in plan["proof"] if edge["id"] == item
            ]
            if "orbit" in record:
                facts = [plain(record["text"])]
            source = citation(record.get("source"))
            if record.get("from_lead"):
                source += " · Reviewed from " + citation(
                    events[record["from_lead"]]["source"]
                )
            provider = " · ".join(
                filter(
                    None, [plain(record["title"]), record["date"], plain(item), source]
                )
            )
            parts.append(
                "**"
                + provider
                + "**\n\n"
                + "\n".join("- " + m for m in dict.fromkeys(facts))
            )
        for trial in plan.get("trials", []):
            parts.append(
                "**Trial · "
                + trial["date"]
                + " · "
                + plain(trial["verdict"])
                + "**  \n"
                + plain(trial["text"])
                + "  \n"
                + citation(trial.get("source"))
            )
            parts.append("\n".join("- " + reading(m) for m in trial["observed"]))
    if report["orphan_trials"]:
        parts.append("## Tests that lost their support")
        for tag in report["orphan_trials"]:
            t = events[tag]
            parts.append(plain(tag) + " · " + t["date"] + " · " + plain(t["text"]))
    if report["questions"]:
        parts.append("## Measurements that could open a test")
        parts.append(
            "Hypothetical only. The displayed boundary values have not been observed."
        )
        for i, q in enumerate(report["questions"], 1):
            groups = [
                reading(m["need"])
                + (" on " + plain(m["system"]) if m["system"] else "")
                for m in q["measure"]
            ]
            parts.append(f"{i}. " + " and ".join(groups))
    parts.extend(
        [
            "---",
            "This brief includes the project and its supporting records at the selected cutoff. "
            "Unreviewed reading suggestions and raw sample arrays are omitted. "
            "Use the notebook export to preserve the full history.",
        ]
    )
    return "\n\n".join(parts) + "\n"
