"""Establish final eligibility using the 30 original recipes only.

This process never calls a post-change encoder. Old byte counts are observable
in the archive before an intervention. No final intervention labels are needed.
"""

from secondwind.codec import PAIRS, SINGLES, measured

from .years import OUT, population, write_json, write_rows


def old_minimum(words):
    return min(measured(words, method) for method in (*SINGLES, *PAIRS))


def screen():
    selected, counts = population("later")
    eligible = []
    for i, (ref, words) in enumerate(selected):
        if not i % 100:
            print("Original attempts", i, "of", len(selected), flush=True)
        n = old_minimum(words)
        if n > 96:
            eligible.append(dict(ref, old=n))
    write_rows(OUT / "eligible.csv", eligible)
    write_json(OUT / "eligible.json", {**counts, "eligible": len(eligible)})
    print("2016 eligible", len(eligible))


if __name__ == "__main__":
    screen()
