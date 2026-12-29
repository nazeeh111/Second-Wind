"""Independent count, split and ordering checks. Does not import the learner or the encoder."""

import csv
import json
import random
from collections import Counter
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import mean
from struct import iter_unpack

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "chronological"
INPUT = ROOT / "inputs"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(name):
    return json.loads((OUT / name).read_text())


def data(name):
    with (OUT / name).open(newline="") as f:
        return list(csv.DictReader(f))


def hashes(split):
    payload = (INPUT / (split + ".i16")).read_bytes()
    return [sha256(payload[j : j + 256]).hexdigest() for j in range(0, len(payload), 256)]


def population(name):
    sites = json.loads((INPUT / "packets.json").read_text())
    columns = sites["columns"]
    dates = json.loads((INPUT / "years.json").read_text())
    stations = dates["source" if name == "source" else "later"]["stations"]
    seen = set(hashes("train"))
    if name != "source":
        seen.update(hashes("source"))
    if name == "later":
        seen.update(hashes("confirmation"))
    exposed = set(hashes("test")) if name == "later" else set()
    keys = hashes(name)
    cases = {}
    dropped = Counter()
    raw = (INPUT / (name + ".i16")).read_bytes()
    check(len(raw) == len(stations) * len(columns) * 68 * 256, "Unexpected cohort length.")
    for i, words in enumerate(iter_unpack("<128h", raw)):
        if -32768 not in words:
            continue
        dropped["with_gaps"] += 1
        sig = keys[i]
        if sig in seen:
            dropped["seen_earlier"] += 1
        elif sig in exposed:
            dropped["seen_other_sites"] += 1
        elif sig in cases:
            dropped["duplicate"] += 1
        else:
            q, j = divmod(i, 68)
            station, col = divmod(q, len(columns))
            cases[sig] = (stations[station], columns[col], j)
    return cases, dict(
        packets=len(keys),
        distinct_with_gaps=len(cases),
        **{k: dropped[k] for k in ("with_gaps", "duplicate", "seen_earlier", "seen_other_sites")},
    )


def validate_cohort(part, rows, counts):
    cases, independent = population(part)
    keys = [r["signature"] for r in rows]
    check(len(keys) == len(set(keys)) == counts["eligible"], "Wrong distinct case count")
    check(dict(counts) == dict(independent, eligible=len(rows)), "Cohort tally changed.")
    for row in rows:
        ident = (row["site"], row["channel"], int(row["packet"]))
        check(
            cases[row["signature"]] == ident and int(row["old"]) > 96,
            "Bad packet or failed threshold",
        )
    included = set(keys)
    check(keys == [k for k in cases if k in included], "Archive order changed.")


def targets(r):
    a, b, c = [int(r[k]) <= 96 for k in ("position", "scale", "joint")]
    return [int(r["always"]) <= 96, c and not (a or b), a, b, c]


def verify_feedback():
    training = data("source.csv")
    validate_cohort("source", training, read("source.json"))
    report = read("learning.json")
    feedback = data("feedback.csv")
    validate_cohort("confirmation", feedback, report["feedback"])
    with (ROOT / "results" / "followup.csv").open(newline="") as f:
        truth = {
            (r["site"], r["channel"], int(r["index"])): r
            for r in csv.DictReader(f)
            if r["split"] == "confirmation" and int(r["missing"]) > 0
        }
    cases = {r["signature"]: truth[(r["site"], r["channel"], int(r["packet"]))] for r in feedback}
    for r in feedback:
        p, q = float(r["by_interaction"]), float(r["feasible"])
        expected = 4 * p * (1 - p / q) if q > 0 else 0
        check(
            0 <= p <= q <= 1 and abs(float(r["conditional"]) - expected) < 1e-12,
            "Conditional score mismatch.",
        )
        check(abs(float(r["uncertain"]) - 4 * p * (1 - p)) < 1e-12, "Uncertainty score mismatch.")
        check(r["old"] == cases[r["signature"]]["old"], "Feedback-year size mismatch.")
    k = ceil(len(cases) / 10)
    selected = {}
    for method, part in report["updates"].items():
        if method == "all_feedback":
            chosen = set(cases)
        elif method.startswith("uniform_"):
            chosen = set(random.Random(int(method[8:])).sample(list(cases), k))
        else:
            order = sorted(feedback, key=lambda r: (-float(r[method]), r["signature"]))
            chosen = {r["signature"] for r in order[:k]}
        marked = {r["signature"] for r in feedback if r["selected_" + method] == "1"}
        check(
            marked == chosen and part["reviewed"] == len(chosen),
            "Feedback budget or selection mismatch.",
        )
        y = [targets(cases[s]) for s in chosen]
        sums = list(map(sum, zip(*y)))
        check(sums[:2] == [part["repair"], part["interaction"]], "Earlier outcome tally changed.")
        selected[method] = sums
    initial = list(map(sum, zip(*(targets(r) for r in training))))
    for method, added in {"initial": [0] * 5, **selected}.items():
        model = read(f"weights/{method}.json")
        check(
            model["sums"] == [a + b for a, b in zip(added, initial, strict=True)],
            "Training outcomes changed.",
        )
        extra = 0 if method == "initial" else report["updates"][method]["reviewed"]
        check(model["cases"] == len(training) + extra, "Training rows changed.")
        check(len(model["trees"]) == 32 and model["seed"] == 5409, "Tree setup changed.")
    return len(training), len(feedback)


def ranking(rows, name):
    order = lambda r: (-float(r[name]), r["signature"])
    if name == "divisor":
        order = lambda r: (-int(r[name]), int(r["old"]), r["signature"])
    return [r["signature"] for r in sorted(rows, key=order)]


def verify_commitment():
    lock = read("frozen.json")
    for key, h in lock["inputs"].items():
        path = (ROOT / key).resolve()
        check(
            path.is_relative_to(ROOT) and sha256(path.read_bytes()).hexdigest() == h,
            "A frozen file changed.",
        )
    pre = data("scores.csv")
    validate_cohort("later", pre, lock["target"])
    check(read("eligible.json") == lock["target"], "Target counts changed.")
    old = data("eligible.csv")
    for a, b in zip(old, pre, strict=True):
        check(all(a[k] == b[k] for k in a), "An old label or input differs.")
    check(set(pre[0]) == set(old[0]) | set(lock["methods"]), "Extra score columns.")
    for method in lock["methods"]:
        check(
            ranking(pre, method)[: ceil(len(pre) / 10)] == lock["selections"][method],
            "Selection changed.",
        )
    return pre, lock["methods"]


def verify_measurements():
    forecasts, methods = verify_commitment()
    measured = data("measured.csv")
    for pre, obs in zip(forecasts, measured, strict=True):
        check(
            pre["signature"] == obs["signature"] and pre["old"] == obs["old"],
            "Old attempt failed to replay.",
        )
        check(int(obs["joint"]) <= int(obs["always"]), "A trial beat the exhaustive minimum.")
    truth = {r["signature"]: targets(r)[:2] for r in measured}
    summary = read("outcomes.json")
    check(
        sha256((OUT / "frozen.json").read_bytes()).hexdigest() == summary["freeze_sha256"],
        "Wrong prediction set.",
    )

    def compare(subset, fraction, stats):
        k = ceil(len(subset) * fraction / 100)
        check(stats["slots"] == k and stats["eligible"] == len(subset), "Incorrect slot count.")
        picks = {}
        for method in methods:
            ids = ranking(subset, method)[:k]
            picks[method] = set(ids)
            expected = list(map(sum, zip(*(truth[i] for i in ids))))
            claimed = stats["policies"][method]
            check(
                expected == [claimed["repair"], claimed["interaction"]], "Reported hits mismatch."
            )
        check(len(picks["repair"] & picks["interaction"]) == stats["overlap"], "Wrong overlap.")
        for i, kind in enumerate(("repair", "interaction")):
            total = sum(truth[r["signature"]][i] for r in subset)
            check(total == stats["possibilities"][kind], "Base rate mismatch.")
            check(
                round(total * k / len(subset), 5) == stats["uniform_expected"][kind],
                "Uniform expectation mismatch.",
            )
            draws = [stats["policies"]["uniform_" + str(j)][kind] for j in range(100, 108)]
            check(
                {"low": min(draws), "high": max(draws), "mean": mean(draws)}
                == stats["uniform_updates"][kind],
                "Random update mismatch.",
            )

    for pct in (5, 10, 20, 50):
        compare(forecasts, pct, summary["by_budget"][str(pct)])
    for name, v in summary["sites"].items():
        subset = [r for r in forecasts if r["site"] == name]
        if subset:
            compare(subset, 10, v)
        else:
            check(v == {"eligible": 0, "slots": 0}, "Invalid empty group.")
    return len(forecasts)


if __name__ == "__main__":
    source, feedback = verify_feedback()
    final = verify_measurements()
    print("Chronological audit passed. Initial", source, "feedback", feedback, "later", final)
