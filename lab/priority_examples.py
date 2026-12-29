"""Export input records only. No confirmation labels are included."""

import json

from .prepare import ROOT, packets
from .triage import table


def build():
    outcomes = table("development")
    examples = []
    counts = {}
    for site, col, i, words in packets("test"):
        label = outcomes.get((site, col, i))
        if label and label["missing"] and counts.get(col, 0) < 6:
            counts[col] = counts.get(col, 0) + 1
            key = f"{site}-{col}-{i}".lower()
            examples.append(dict(id=key, words=list(words), old_minimum=label["old"], budget=96))
    (ROOT.parent / "examples" / "queue.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in examples)
    )


if __name__ == "__main__":
    build()
