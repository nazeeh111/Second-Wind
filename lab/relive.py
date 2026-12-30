"""Build a local, interactive replay of a published materials comparison.

Use --download once for the pinned source data, or pass --folder. Outputs,
including the interactive document, contain measurements. Keep them local.
"""

import argparse
import base64
import os
import re
from dataclasses import replace
from html import escape
from pathlib import Path

from secondwind.early import Problem, decide
from secondwind.followthrough import assess
from secondwind.journal import canonical
from secondwind.partial import Panel, Row, plain
from secondwind.regionproof import verify_region
from secondwind.regions import region
from secondwind.schema import check
from secondwind.screen import answer, request
from secondwind.screenproof import verify

from .precision import read, reconstruct, winners
from .screen_inputs import ROOT, SOURCE

STATIC = ROOT / "secondwind/static"
DEST = ROOT / ".work/arrival"
NAMES = {
    "bulk_modulus_kv": "Bulk modulus",
    "mbj_bandgap": "Electronic band gap",
    "formation_energy_peratom": "Formation energy per atom",
    "magmom_oszicar": "Magnetic moment",
    "epsx": "Dielectric response",
    "optb88vdw_bandgap": "Electronic band gap",
}


def later_panel(case):
    # Match the interactive six-decimal screen. lab.precision separately
    # checks the original decimal strings at arbitrary precision.
    excluded = {r.id for r in case.table.rows}
    ids = sorted(set(case.source) - excluded, key=lambda k: (case.source[k][0], k))
    rows = []
    for j, key in enumerate(ids):
        y, *x = (round(v * 1000000) for v in case.source[key])
        v = x[case.names.index(case.table.methods[-1])]
        target = x[case.names.index(case.control)] if case.control else 0
        group = "All" if case.control else "lower" if j < len(ids) // 2 else "upper"
        rows.append(Row(key, group, y, target, tuple(x[:3]), (v, v)))
    if not case.control:
        for group in ("lower", "upper"):
            keys = [i for i, r in enumerate(rows) if r.group == group]
            least = min(
                sum(abs(rows[i].observed - rows[i].old[k]) for i in keys)
                for k in range(3)
            )
            base, extra = divmod(least * 9 // 10, len(keys))
            for j, i in enumerate(keys):
                rows[i] = replace(rows[i], target=base + int(j < extra))
    return Panel(case.table.methods, case.table.target, tuple(rows))


def inline(data):
    def uri(file, mime):
        return (
            "data:"
            + mime
            + ";base64,"
            + base64.b64encode((STATIC / file).read_bytes()).decode()
        )

    source = (ROOT / "Start.html").read_text()
    source = source.replace(
        "secondwind/static/mark.svg", uri("mark.svg", "image/svg+xml")
    )
    source = re.sub(
        r'<link rel="stylesheet" href="secondwind/static/(\w+\.css)">',
        lambda m: (
            "<style>"
            + (STATIC / m[1])
            .read_text()
            .replace("Geist.ttf", uri("Geist.ttf", "font/ttf"))
            + "</style>"
        ),
        source,
    )
    pattern = r'<script defer src="secondwind/static/(\w+\.js)"></script>'
    scripts = re.findall(pattern, source)
    check(
        scripts == ["early.js", "columns.js", "verify.js", "next.js"],
        "Unexpected scripts in the reader.",
    )
    source = re.sub(pattern, "", source)
    payload = canonical(data).replace("<", "\\u003c")
    code = (
        "window.ARCHIVED_SCREEN="
        + payload
        + ";\n"
        + "\n".join((STATIC / file).read_text() for file in scripts)
    )
    check("</script" not in code.lower(), "Unsafe script boundary.")
    license_text = escape((STATIC / "OFL.txt").read_text())
    source = source.replace("Next measurement</title>", "Archived test</title>")
    return source.replace(
        "</body>",
        '<template id="license">'
        + license_text
        + "</template><script>"
        + code
        + "</script></body>",
    )


def write(path, content):
    check(not path.is_symlink(), "Refusing to replace a link.")
    if path.exists():
        check(
            path.read_bytes() == content.encode(),
            "Replay destination changed. Choose a new --out directory.",
        )
    else:
        with path.open("xb") as f:
            f.write(content.encode())
    check(path.read_bytes() == content.encode(), "Could not verify the replay.")


def build(number, folder, download, destination, *, html=True):
    kind, selection = winners()[number - 1]
    case = reconstruct(kind, selection, folder, download)
    expected = read("results/precision.json")["cases"][number - 1]
    t = case.table
    check(
        expected["case"] == case.panel
        and expected["panel"] == t.identity()
        and expected["ids"] == case.requested,
        "The selected comparison has changed.",
    )
    indices = [
        next(i for i, r in enumerate(t.rows) if r.id == k) for k in case.requested
    ]
    proof = region(t, case.requested)
    verify_region(t, proof)
    before = request(t, indices)
    received = before
    for key in case.requested:
        received = received.replace(
            "\n" + key + ",,", "\n" + key + "," + plain(case.truth[key]) + ","
        )
        single = t.update([(key, (case.truth[key],) * 2)])
        check(
            verify(single, decide(Problem(single)).receipt(single)) == "open",
            "One reading settled the case.",
        )
    after = answer(t, received, bound=True)
    check(after == case.observed, "Wrong assignment.")
    recipe = decide(Problem(after)).receipt(after)
    later = later_panel(case)
    outcome = assess(after, recipe, later)
    check(
        outcome["frozen"]["passed"] == expected["other_pass"]["frozen"],
        "Interactive follow-up changed the full-precision verdict.",
    )
    label = case.panel.split("/")[0]
    data = {
        "name": NAMES[label] + " " + str(number),
        "panel": case.panel,
        "table": t.csv(),
        "cases": case.requested,
        "answers": received,
        "later": later.csv(),
        "competitor": case.control,
    }
    directory = destination / ("replay-" + str(number))
    files = {
        "study.screen.csv": t.csv(),
        "study.readings.csv": received,
        "request.csv": before,
        "study.proof.json": canonical(proof) + "\n",
        "cost.proof.json": canonical(case.receipt) + "\n",
        "after.screen.csv": after.csv(),
        "after.proof.json": canonical(recipe) + "\n",
        "other.screen.csv": later.csv(),
    }
    if html:
        files["Open replay.html"] = inline(data)
    check(not directory.is_symlink(), "Choose a regular local directory.")
    directory.mkdir(parents=True, exist_ok=True)
    for filename, content in files.items():
        write(directory / filename, content)
    print(
        "Verified", case.panel, "·", len(t.open), "readings unresolved before the pair."
    )
    print(
        "Follow-up",
        outcome["cases"],
        "other IDs ·",
        "passed" if outcome["frozen"]["passed"] else "missed",
        "· passed alone",
        ", ".join(outcome["passing_alone"]) or "none",
    )
    if html:
        print("Open", directory / "Open replay.html")
    return directory


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=DEST)
    parser.add_argument("--case", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    build(args.case, args.folder, args.download, args.out)
