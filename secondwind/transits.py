"""Connect newly available timing solutions to preserved observations in the journal."""

from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
from itertools import combinations

from .planner import Index, active_at
from .schema import check, string
from .sky import RULE, analyse, check_light, check_orbit


def _marker(target):
    return dict(metric="transit_timing", value=1, unit="solution", where={"target": target})


def _flag(target, n):
    return dict(metric="phase_screen", value=n, unit="flag", where={"target": target})


def validate_attachment(e):
    if "photometry" in e:
        x = e["photometry"]
        check_light(x)
        check(e.get("source"), "Name the source of the photometry.")
        check(
            not any(k in e for k in ("alternatives", "requires", "packet", "excludes", "salvage")),
            "A light curve has a fixed screening protocol.",
        )
        check(
            e.get("needs") == [dict(_marker(x["target"]), op="=")]
            and e.get("accept") == [dict(_flag(x["target"], 1), op="=")],
            "Use the standard targets for an automated transit screen.",
        )
    if "orbit" in e:
        orbit = e["orbit"]
        check_orbit(orbit)
        string(e.get("planet"), "a planet label", 100)
        check(
            e["grade"] in ("reported", "measured")
            and not e.get("requires")
            and not e.get("excludes")
            and e.get("offers") == [_marker(orbit["target"])],
            "Use a complete, sourced orbital solution with its own target.",
        )
    elif "planet" in e:
        raise ValueError("A planet label needs a timing solution.")


def read_source(data, kind):
    """Read a complete instrument file, never a path or code from the file."""
    check(isinstance(data, dict), "Supply one source object.")
    fields = {"id", "date", "source", "title", "target"}
    extra = {"points", "band"} if kind == "light" else {"planet", "period", "epoch", "duration"}
    check(
        set(data) == fields | extra,
        f"Use exactly these keys in the {kind} file: " + ", ".join(sorted(fields | extra)),
    )
    event = {k: data[k] for k in ("id", "title", "source", "date")}
    target = data["target"]
    if kind == "light":
        light = {k: data[k] for k in ("target", "band", "points")}
        check_light(light)
        return dict(
            event,
            type="idea",
            kind="experiment",
            field="Stellar photometry",
            photometry=light,
            observation=f"{len(light['points'])} observations of {target} survive. The archive needs an orbital period and a time reference to test a specific transit prediction.",
            cause="Sparse measurements spread over many orbits can hide a repeating dip in brightness.",
            rival="A faint visit may reflect ordinary stellar variability or an instrument problem.",
            test="Use a published period, transit center and duration for the same star. Check at least three observations from two separate transits. Compare the dimming with other possible timings.",
            needs=[dict(_marker(target), op="=")],
            accept=[dict(_flag(target, 1), op="=")],
        )
    orbit = {k: data[k] for k in ("target", "period", "epoch", "duration")}
    check_orbit(orbit)
    string(data["planet"], "a planet label", 100)
    return dict(
        event,
        type="evidence",
        field="Transit timing",
        grade="reported",
        orbit=orbit,
        planet=data["planet"],
        offers=[_marker(target)],
        text=f"{data['planet']} at {target}. Reference transit {orbit['epoch']} BJD, period {orbit['period']} days, duration {orbit['duration']} days. Use one time system throughout.",
    )


def receipt_id(idea, orbit):
    data = "|".join((RULE, idea["id"], orbit["id"]))
    return "fold." + sha256(data.encode()).hexdigest()[:24]


def pending(events, when):
    index = Index(active_at(events, when))
    known = {e["id"] for e in events}
    orbits = defaultdict(list)
    for e in index.evidence:
        if "orbit" in e and e["id"] not in index.challenges:
            orbits[e["orbit"]["target"]].append(e)
    for e in index.by_id.values():
        if "photometry" not in e or e["id"] in index.challenges:
            continue
        for orbit in orbits[e["photometry"]["target"]]:
            if receipt_id(e, orbit) not in known:
                yield e, orbit


def observe(idea, solution, when):
    light = idea["photometry"]
    result = analyse(light, solution["orbit"])
    count = len(result["indices"])
    n = result["visits"]
    state = result["verdict"]
    flag = {"insufficient": [0, 1], "pass": 1, "miss": 0}[state]
    recorded = [
        _flag(light["target"], flag),
        dict(metric="in_window", value=count, unit="samples"),
        dict(metric="observed_transits", value=n, unit="cycles"),
    ]
    if result["depth_mmag"] is not None:
        recorded.append(dict(metric="mean_dimming", value=result["depth_mmag"], unit="mmag"))
    if result["tail"] is not None:
        recorded.extend(
            [
                dict(metric="phase_tail", value=result["tail"], unit="fraction"),
                dict(metric="five_minute_stability", value=result["robust5"], unit="fraction"),
            ]
        )
    detail = f"Predicted windows contain {count} of {result['points']} measurements in {n} distinct orbits. "
    if state == "insufficient":
        detail += "Too few sampled transits for this screen."
    else:
        detail += (
            f"{100 * result['tail']:.2f}% of sufficiently sampled offsets scored at least as high. "
        )
        detail += (
            "Candidate for review only." if state == "pass" else "Below the screening requirement."
        )
    from .journal import fingerprint

    return dict(
        type="trial",
        id=receipt_id(idea, solution),
        idea=idea["id"],
        date=when,
        using=[solution["id"]],
        observed=recorded,
        verdict={"insufficient": "uncertain", "pass": "pass", "miss": "fail"}[state],
        source=f"Local phase screen · {RULE} · {fingerprint([light, solution['orbit']])}",
        text=detail,
    )


def timing_outcomes(report, index):
    """List decisions from active, locally evaluated clocks for a single named planet."""
    by_planet = defaultdict(list)
    for plan in report["plans"]:
        if len(plan["ids"]) != 1 or plan["standing"] == "disputed":
            continue
        source = index.by_id[plan["ids"][0]]
        if "orbit" not in source:
            continue
        key = receipt_id(report["idea"], source)
        test = next((r for r in plan["trials"] if r["id"] == key), None)
        if test is not None:
            by_planet[source["planet"]].append(
                dict(id=source["id"], date=source["date"], trial=key, verdict=test["verdict"])
            )
    return [
        dict(planet=planet, results=sorted(versions, key=lambda r: (r["date"], r["id"])))
        for planet, versions in sorted(by_planet.items())
        if len({r["verdict"] for r in versions}) > 1
    ]


def timing_checks(report, index):
    """Compare independent claims about the same named planet, keeping both sources.

    At the older reference epoch, find the nearest predicted transit under the later
    solution. Nonoverlapping windows warrant review, even when neither test succeeded.
    """
    sources = [
        index.by_id[k] for plan in report["plans"] for k in plan["ids"] if "orbit" in index.by_id[k]
    ]
    pairs = []
    for earlier, later in combinations(sorted(sources, key=lambda r: (r["date"], r["id"])), 2):
        if earlier["planet"] != later["planet"]:
            continue
        a, b = earlier["orbit"], later["orbit"]
        t0, t1 = Decimal(str(a["epoch"])), Decimal(str(b["epoch"]))
        p = Decimal(str(b["period"]))
        cycles = int(((t0 - t1) / p).to_integral_value())
        diff = t1 + cycles * p - t0
        if 2 * abs(diff) > Decimal(str(a["duration"])) + Decimal(str(b["duration"])):
            pairs.append(
                dict(
                    first=earlier["id"],
                    second=later["id"],
                    cycles=cycles,
                    offset_hours=float(diff * 24),
                    reference=a["epoch"],
                )
            )
    return pairs
