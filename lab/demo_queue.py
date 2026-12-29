"""Make a synthetic input file locally. Does not use any archived sensor readings."""

import json
import random
from pathlib import Path

from secondwind.codec import SINGLES, measured
from secondwind.experiment import simulated_packet
from secondwind.transfer import sizes

ROOT = Path(__file__).resolve().parents[1]


def cases():
    for seed in range(25):
        words = simulated_packet()
        if seed:
            rng = random.Random(seed)
            words = [x + 10 * rng.randint(-seed, seed) if x != -32768 else x for x in words]
        old = min([measured(words, method) for method in SINGLES] + sizes(words, 0))
        yield dict(id=f"simulated-{seed}", words=words, old_minimum=old, budget=96)


def write():
    folder = ROOT / ".work"
    folder.mkdir(exist_ok=True)
    path = folder / "simulation.jsonl"
    content = "".join(json.dumps(row) + "\n" for row in cases())
    if path.exists():
        if path.read_text() != content:
            raise ValueError(
                "A different simulation file already exists. Keep it in a separate directory."
            )
    else:
        path.write_text(content)
    print(path)


if __name__ == "__main__":
    write()
