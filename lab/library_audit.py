"""Read and verify the library proofs using only Python's standard library.

Does not import the optimizer or its CSV reader. All calculations on the
reported rounded scale use integers, including checks of compound witnesses.
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".work/partners"
COLUMNS = ("DNN 1", "DNN 2", "DNN 3", "DNN 4", "LEAR 56", "LEAR 84", "LEAR 1092", "LEAR 1456")


def read(p):
    return json.loads((ROOT / p).read_text())


def require(test):
    if not test:
        raise ValueError("Library proof or summary differs from the archived inputs.")


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def collect(folder):
    files = read("results/partners-frozen.json")["files"]
    by_block = {}
    for tag, expected in files.items():
        path = folder / f"Forecasts_{tag}_DNN_LEAR_ensembles.csv"
        require(sha256(path.read_bytes()).hexdigest() == expected)
        data = defaultdict(list)
        with path.open(newline="") as src:
            for idx, row in enumerate(csv.DictReader(src)):
                day = idx // (28 * 24) * 28
                half = int(row[""][11:13]) // 12

                def val(name, row=row):
                    return round(Fraction(row[name]) * 1000000)

                y = val("Real price")
                data[day, half].append(
                    (abs(val("LEAR Ensemble") - y), *[val(n) - y for n in COLUMNS])
                )
        for day in range(0, 728, 28):
            groups = tuple(data[day, h] for h in range(2))
            require(all(len(g) == 336 for g in groups))
            by_block[tag, day] = groups
    return by_block


def excess(row, ids, weights):
    return sum(row[i + 1] * w for i, w in zip(ids, weights, strict=True))


def verify_weights(groups, ids, weights, delta=0):
    require(
        len(ids) == len(weights)
        and sum(weights) > 0
        and all(type(x) is int and x >= 0 for x in weights)
    )
    for g in groups:
        error = sum(abs(excess(row, ids, weights)) for row in g)
        require(error <= sum(row[0] + delta for row in g) * sum(weights))


def lower_bound(groups, ids, terms, delta=0):
    # Sum signed estimation errors minus absolute reference errors. The result
    # is linear in method weights and cannot exceed the corresponding weighted
    # sum of group excess losses. Positive for every column proves exclusion.
    require(terms)
    scores = [0] * 8
    for pos, weights, amount in terms:
        require(
            pos in (0, 1)
            and amount > 0
            and len(ids) == len(weights)
            and sum(weights) > 0
            and min(weights) >= 0
        )
        for row in groups[pos]:
            s = excess(row, ids, weights)
            sign = (s > 0) - (s < 0)
            for i in range(8):
                scores[i] += amount * (sign * row[i + 1] - row[0] - delta)
    require(all(scores[k] > 0 for k in ids))
    return scores


def verify_minimum(groups, ids, entry, delta=0):
    if entry["status"] == "undecided":
        return None
    require(entry["status"] in ("blocked", "feasible"))
    masks = []
    for positions, terms in entry["blocked"]:
        members = [ids[i] for i in positions]
        values = lower_bound(groups, members, terms, delta)
        masks.append({k for k in ids if values[k] > 0})
    if entry["status"] == "blocked":
        require(set(ids) in masks)
        return 0
    chosen = [ids[i] for i in entry["members"]]
    require(len(set(chosen)) == len(chosen) and min(entry["weights"]) > 0)
    verify_weights(groups, chosen, entry["weights"], delta)
    for size in range(1, len(chosen)):
        for sub in combinations(ids, size):
            require(any(set(sub) <= mask for mask in masks))
    return len(chosen)


def verify_trajectory(groups, states, order):
    count = Counter()
    prev = None
    require(len(states) == 7)
    for i, r in enumerate(states, 2):
        count["prefixes"] += 1
        current = order[:i]
        if prev is not None:
            score = prev[current[-1]]
            floor = min(prev[k] for k in current[:-1])
            count["arrivals"] += 1
            require(r["prior"]["excluded"] == (score > 0))
            require(
                r["prior"]["minimum"]
                == (None if score > 0 else str(Fraction(floor, floor - score)))
            )
            count["excluded"] += int(score > 0)
        else:
            require("prior" not in r)
        count[r["status"]] += 1
        if r["status"] == "blocked":
            prev = lower_bound(groups, current, r["support"])
        else:
            require(r["status"] == "feasible")
            verify_weights(groups, current, r["weights"])
            if prev is not None:
                require(score <= 0)
                require(
                    Fraction(r["weights"][-1], sum(r["weights"]))
                    >= Fraction(r["prior"]["minimum"])
                )
                count["reopened"] += 1
                count[r["kind"]] += 1
                last = current[-1]
                alone = all(
                    sum(abs(row[last + 1]) for row in g) <= sum(row[0] for row in g)
                    for g in groups
                )
                require(alone == (r["kind"] == "single"))
                if r["kind"] == "pair":
                    j, mix = r["pair"]
                    w = Fraction(mix)
                    require(0 < w < 1 and 0 <= j < i - 1)
                    verify_weights(
                        groups, [current[j], last], [w.numerator, w.denominator - w.numerator]
                    )
                if "three" in r:
                    members, weights = r["three"]
                    count["three"] += 1
                    verify_weights(groups, [current[j] for j in members], weights)
            prev = None
    return count


def verify_paths(panels):
    study = read("results/library.json")
    expected = set()
    total = Counter()
    for label, ids in (("forward", list(range(8))), ("reverse", list(range(7, -1, -1)))):
        archive = []
        combined = Counter()
        for tag, goal in study[label]["markets"].items():
            transcript = read(CACHE / f"library-{label}-{tag}.json")
            require(len(transcript) == 26)
            archive.extend(transcript)
            observed = Counter()
            for k, records in enumerate(transcript):
                observed.update(verify_trajectory(panels[tag, k * 28], records, ids))
                for m, entry in enumerate(records, 2):
                    if entry.get("kind") == "larger":
                        expected.add((tag, 28 * k, label, m))
            require(observed == Counter(goal))
            combined.update(observed)
        require(digest(archive) == study[label]["transcript_sha256"])
        require(combined == Counter(study[label]["total"]))
        total.update(combined)
    require(
        expected == {(x["market"], x["day"], x["order"], x["prefix"]) for x in study["larger"]}
    )
    return expected, total


def verify_cases(panels, expected):
    report = read("results/minima.json")
    proof = read(CACHE / "minima.json")
    require(digest(proof) == report["proof_sha256"])
    complete = Counter()
    seen = set()
    transitions = []
    for record in proof:
        name, day = record["market"], record["day"]
        require((name, day) not in seen)
        seen.add((name, day))
        groups = panels[name, day]
        k = verify_minimum(groups, list(range(8)), record["full"])
        complete[str(k) if k else record["full"]["status"]] += 1
        for move in record["changes"]:
            order, prefix = move["order"], move["prefix"]
            expected.remove((name, day, order, prefix))
            ids = (list(range(8)) if order == "forward" else list(range(7, -1, -1)))[:prefix]
            k = verify_minimum(groups, ids, move["nominal"])
            require(k and k >= 3 and k == move["minimum"])
            require(move["methods"] == [ids[i] for i in move["nominal"]["members"]])
            stable = []
            for shift in (2, 1000, 10000):
                p = move["shifts"][str(shift)]
                if p["before"] == "blocked":
                    lower_bound(groups, ids[:-1], p["support"], shift)
                    loose = verify_minimum(groups, ids, p["relaxed"], shift)
                    if loose == k:
                        strict = verify_minimum(groups, ids, p["strict"], -shift)
                        if strict == k:
                            stable.append(shift)
                elif p["before"] == "feasible":
                    verify_weights(groups, ids[:-1], p["weights"], shift)
                else:
                    require(p["before"] == "undecided")
                require(p["stable"] == (shift in stable))
            require(stable == move["stable"])
            transitions.append(
                {key: v for key, v in move.items() if key not in ("nominal", "shifts")}
            )
    require(seen == set(panels) and not expected and transitions == report["changes"])
    require(complete == Counter(report["full"]))
    return len(transitions)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=CACHE / "data")
    panels = collect(cli.parse_args().folder)
    expected, totals = verify_paths(panels)
    print(
        "Verified",
        totals["prefixes"],
        "libraries and",
        totals["arrivals"],
        "candidate screens.",
        flush=True,
    )
    print(
        "Checked",
        verify_cases(panels, expected),
        "higher-order transitions and",
        len(panels),
        "full libraries.",
    )
