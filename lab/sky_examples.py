"""Build the public photometry reader and two editable replay examples."""

import json

from secondwind.transits import observe, read_source

from .photometry import ORIGIN, ROOT
from .sky import inputs

NOW = "2026-12-29"
TABLE = "https://arxiv.org/pdf/1803.06187#page=2"


def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write():
    exposures = json.loads((ROOT / "results" / "sky.json").read_text())
    reference = json.loads((ROOT / "results" / "clock-sources.json").read_text())["cases"]
    timing = json.loads((ROOT / "results" / "epoch.json").read_text())
    small = {k: {z: v[z] for z in ("matched", "mismatched")} for k, v in exposures.items()}
    schedule = json.loads((ROOT / "results" / "schedule.json").read_text())
    extra = {
        k: {z: schedule[k][z] for z in ("matched", "mismatched", "changes")} for k in exposures
    }
    catalogue = []
    records = []
    for entry, clean in zip(inputs(), inputs(True), strict=True):
        name, light, orbit = entry["name"], entry["light"], entry["orbit"]
        hip = light["target"].split()[1]
        strict_times = {t for t, _ in clean["light"]["points"]}
        accepted = exposures["accepted"]["cases"][name]
        zero = exposures["flag_zero"]["cases"][name]
        link = ORIGIN + f"HIP{int(hip):07d}_1.tbl"
        catalogue.append(
            dict(
                **entry,
                schedule=dict(
                    orbit=schedule["records"][name]["orbit"],
                    result=schedule["accepted"]["cases"][name],
                    clean=schedule["flag_zero"]["cases"][name],
                    source=schedule["records"][name]["source"],
                ),
                result=accepted,
                clean=zero,
                source=link,
                good=[i for i, (t, _) in enumerate(light["points"]) if t in strict_times],
            )
        )
        if hip not in ("98505", "7562", "11397"):
            continue
        title = {
            "98505": "Recover a transit in old starlight",
            "7562": "Check conflicting transit predictions",
            "11397": "Check whether the WASP-33 b signal survives a new clock",
        }[hip]
        project = dict(id="hip-" + hip, title=title, date="1997-12-31", source=link, **light)
        solution = dict(
            id="timing-" + hip + "-2018",
            title="Published timing for " + name,
            date="2018-03-16",
            source=TABLE,
            planet=name,
            **orbit,
        )
        write_json(ROOT / "examples" / ("hip-" + hip + ".light.json"), project)
        write_json(ROOT / "examples" / ("hip-" + hip + "-2018.orbit.json"), solution)
        if hip == "11397":
            continue
        idea = read_source(project, "light")
        evidence = read_source(solution, "orbit")
        records += [idea, evidence, observe(idea, evidence, NOW)]
        if hip == "7562":
            patra = timing["accepted"]["comparisons"][1]
            update = dict(
                id="timing-7562-2020",
                title="Later transit times for WASP-18 b",
                date="2020-12-31",
                source=patra["source"],
                planet=name,
                **patra["checks"]["both"]["orbit"],
            )
            write_json(ROOT / "examples" / "hip-7562-2020.orbit.json", update)
            revised = read_source(update, "orbit")
            records.extend([revised, observe(idea, revised, NOW)])
    audit = []
    for case in timing["accepted"]["comparisons"]:
        audit.append(
            dict(
                name=case["name"],
                source=case["source"],
                offset=case["align"]["offset_hours"],
                checks={
                    k: dict(orbit=row["orbit"], result=row["result"])
                    for k, row in case["checks"].items()
                },
            )
        )
    write_json(
        ROOT / "secondwind" / "data" / "sky.json",
        dict(
            stars=catalogue,
            stats=small,
            solutions=audit,
            schedule=extra,
            schedule_date=schedule["date"],
            reference=reference,
        ),
    )
    return records


if __name__ == "__main__":
    print([r["id"] for r in write()])
