"""Freeze the example evidence paths for a portable reader. Never read a private notebook."""

import json
from pathlib import Path

from secondwind.api import DATA, archive, html_file, laboratory
from secondwind.contrasts import changes_in_cases, compare_cases
from secondwind.journal import changes, inspect
from secondwind.language import STOP
from secondwind.schema import relate, validate

ROOT = Path(__file__).resolve().parents[1]
DAY = "2026-12-29"


def summary():
    metrics = json.loads((ROOT / "results/metrics.json").read_text())
    obj = {k: metrics[k] for k in ("primary", "by_budget", "by_missing", "shuffled")}
    path = ROOT / "results/followup.json"
    if path.is_file():
        obj["extension"] = {
            name: {
                k: v for k, v in part.items() if k in ("total", "unresolved", "gaps", "complete")
            }
            for name, part in json.loads(path.read_text()).items()
            if isinstance(part, dict)
        }
    (DATA / "summary.json").write_text(json.dumps(obj, indent=2) + "\n")


def compile_reader():
    events = json.loads((DATA / "notebook.json").read_text())
    history = []
    by_id = {}
    states = [[]]
    for i, e in enumerate(events, 1):
        validate(e)
        relate(e, by_id)
        if e["id"] in by_id or e["date"] > DAY:
            raise ValueError("Unexpected example event")
        by_id[e["id"]] = e
        history.append(dict(seq=i, record=e, active=True, challenged=False))
        states.append(inspect(events[:i], DAY))
    removal = {}
    for e in events:
        after = inspect(
            events + [dict(type="withdraw", date=DAY, id="preview/only", target=e["id"])], DAY
        )
        removal[e["id"]] = dict(changes=changes(states[-1], after), ideas=after)
    registry = []
    index = {}

    def pool(ideas):
        refs = []
        for r in ideas:
            encoded = json.dumps(r, sort_keys=True)
            if encoded not in index:
                index[encoded] = len(registry)
                registry.append(r)
            refs.append(index[encoded])
        return refs

    pairs = [compare_cases(events[:i]) for i in range(len(events) + 1)]
    differences = [
        changes(items, states[-1]) + changes_in_cases(pairs[i], pairs[-1])
        for i, items in enumerate(states)
    ]
    from secondwind.brief import render

    final = dict(history=history, ideas=states[-1], revision=len(events), as_of=DAY)
    briefs = {r["idea"]["id"]: render(final, r["idea"]["id"]) for r in states[-1]}
    states = [pool(items) for items in states]
    for v in removal.values():
        v["ideas"] = pool(v["ideas"])
    from secondwind.agenda import exercise

    return dict(
        agenda=exercise(events, DAY),
        briefs=briefs,
        registry=registry,
        archive=archive(events),
        day=DAY,
        stop=sorted(STOP),
        history=history,
        states=states,
        contrasts=pairs,
        differences=differences,
        without=removal,
        laboratory=laboratory(),
        model=json.loads((DATA / "models/bridges.json").read_text()),
    )


if __name__ == "__main__":
    summary()
    obj = compile_reader()
    file = ROOT / "Second Wind.html"
    file.write_text(html_file(obj))
    print(file.name, len(obj["history"]), "events", file.stat().st_size, "bytes")
