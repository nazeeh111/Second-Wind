"""Ask whether any cheap test or pair can settle the current comparison."""

import argparse
import json
import os
from collections import Counter

from secondwind.design import design
from secondwind.designproof import verify_design
from secondwind.early import Problem, decide
from secondwind.journal import canonical, fingerprint
from secondwind.partial import interval, read_panel
from secondwind.schema import check
from secondwind.screenproof import verify

from .arrival_audit import PRIVATE, ROOT


def row_state(t):
    result = decide(Problem(t))
    return verify(t, result.receipt(t))


def examine(item, out, scopes, examples):
    table = read_panel(item["csv"])
    entry = item["expected"]
    if entry["state"] == "already":
        return
    picks = entry["scores"]["proof"]["rows"]
    if not picks:
        return
    for k in range(0, len(picks), 4):
        recommendation, proof = design(table)
        certified = verify_design(table, proof)
        count = recommendation["additional_solves"]
        check(
            certified
            == {k: v for k, v in recommendation.items() if k != "additional_solves"},
            "Inconsistent price certificate.",
        )
        # Include the separate projected solve in the order heuristic.
        stats = Counter(
            rounds=1,
            options=certified["options"],
            extra_solves=count + 1,
            cuts=len(proof["cuts"]),
            blends=len(proof["blends"]),
        )
        outcomes = {}
        ids = {r.id: i for i, r in enumerate(table.rows)}
        for goal, name in (("reopen", "reopened"), ("rule_out", "blocked")):
            request = certified[goal]
            status = request["status"]
            if status != "minimum":
                stats[goal + "_" + status] += 1
                continue
            keys = request["cases"]
            n = len(keys)
            check(n == request["cost"] == request["lower_bound"], "Unexpected price.")
            label = f"{goal}_{n}"
            stats[label] += 1
            # The bound uses hypothetical values. Only now reveal these rows
            # in a throwaway copy. Neither branch changes the historical run.
            changes = [(key, interval(item["actual"][ids[key]])) for key in keys]
            actual = row_state(table.update(changes))
            check(actual in ("open", entry["state"]), "Impossible actual outcome.")
            outcomes[goal] = actual
            stats[label + "_" + actual] += 1
            stats["counterfactual_cost"] += n
            if n == 2 and actual == name:
                for only in changes:
                    check(
                        row_state(table.update([only])) == "open",
                        "The pair was not necessary.",
                    )
                examples.append(
                    {"panel": entry["case"], "prior_readings": k, "outcome": name}
                )
        scopes["all_rounds"].update(stats)
        if k == 0:
            scopes["first_round"].update(stats)
        record = {
            "name": entry["case"],
            "csv": table.csv(),
            "round": k // 4,
            "result": recommendation,
            "proof": proof,
            "outcomes": outcomes,
        }
        out.write(canonical(record) + "\n")
        table = table.update(
            [(table.rows[i].id, interval(item["actual"][i])) for i in picks[k : k + 4]]
        )
    check(row_state(table) == entry["state"], "Unexpected final state.")


def run():
    path = PRIVATE / "designs.jsonl"
    result = {}
    with path.open("w") as out:
        for task, prefix in (("materials", ""), ("competitor", "transfer-")):
            scopes = {"all_rounds": Counter(), "first_round": Counter()}
            examples = []
            with (PRIVATE / (prefix + "browser.jsonl")).open() as src:
                for i, item in enumerate(map(json.loads, src)):
                    entry = item["expected"]
                    if entry["regime"] == "coarse" and not entry["case"].startswith(
                        "co2_RM_8852/"
                    ):
                        examine(item, out, scopes, examples)
                    if i % 100 == 0:
                        print(task, i, scopes["all_rounds"]["rounds"], flush=True)
            check(
                scopes["first_round"]["rounds"] == (45 if not prefix else 89),
                "Missing initial states.",
            )
            check(
                scopes["all_rounds"]["rounds"] == (215 if not prefix else 587),
                "Missing adaptive states.",
            )
            result[task] = {
                **{k: dict(sorted(v.items())) for k, v in scopes.items()},
                "actual_joint_examples": examples,
            }
    result["trace_digest"] = fingerprint(
        list(map(json.loads, path.read_text().splitlines()))
    )
    (ROOT / "results/designs.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


def audit_browser():
    n = 0
    with (
        (PRIVATE / "designs.jsonl").open() as src,
        (PRIVATE / "design-proofs.jsonl").open() as proofs,
    ):
        for study, proof in zip(src, proofs, strict=True):
            item = json.loads(study)
            result = verify_design(read_panel(item["csv"]), json.loads(proof))
            check(
                result
                == {
                    k: v for k, v in item["result"].items() if k != "additional_solves"
                },
                "Browser evidence and Python prices disagree.",
            )
            n += 1
    check(n == 802, "Incomplete browser audit.")
    print("Verified", n, "browser designs.")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-browser", action="store_true")
    if parser.parse_args().verify_browser:
        audit_browser()
    else:
        run()
