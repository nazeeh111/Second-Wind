"""Candidate stopping observations. Everything here is a suggestion for human review."""

import re

from .discovery import possible_requirements
from .language import suggestion
from .planner import Index, active_at

# Keep the trigger and enough adjacent text to inspect negation and the stated reason.
CUES = (
    (
        "design",
        re.compile(
            r"\b(?:abandoned|shelved|discarded|rejected|scrapped|suspended|discontinued|put on hold|ruled out|stopped pursuing)\b",
            re.I,
        ),
    ),
    (
        "question",
        re.compile(
            r"\b(?:remains? (?:unclear|open|unknown|unsolved|uncertain)|open (?:question|problem)|we (?:do not|don't) know|unresolved|yet to (?:show|establish|determine))\b",
            re.I,
        ),
    ),
    (
        "experiment",
        re.compile(
            r"\b(?:failed to|failure to|could not|couldn't|unable to|unsuccessful|no (?:measurable |significant |added )?(?:benefit|effect|improvement|signal|evidence)|did not (?:meet|improve|work|replicate|reproduce|survive|reach|detect|resolve|achieve|fit)|insufficient (?:data|sampling|power|precision|resolution|sensitivity)|below the detection limit)\b",
            re.I,
        ),
    ),
    (
        "discovery",
        re.compile(
            r"\b(?:limited by|prevented (?:us|the)|infeasible|unattainable|currently impractical|too (?:costly|noisy|slow|expensive|fragile)|lack of (?:precision|time|funding|data|resources|sensitivity))\b",
            re.I,
        ),
    ),
)
NEGATED = re.compile(
    r"\b(?:never|not|no longer|have not|has not|was not|is not|cannot be|wasn't|isn't)\s+(?:yet\s+)?$",
    re.I,
)


def excerpts(text):
    spans = re.split(r"(?<=[.!?])\s+|\n+", text)
    for i, line in enumerate(spans):
        if len(line) < 16:
            continue
        if re.search(
            r"\b(?:finally (?:worked|work|succeeded)|now (?:works?|had a fit|meets?|succeeds?)|subsequently (?:worked|succeeded))\b",
            line,
            re.I,
        ):
            continue
        for kind, pattern in CUES:
            hit = next(
                (m for m in pattern.finditer(line) if not NEGATED.search(line[: m.start()])), None
            )
            if hit:
                start = max(0, hit.start() - 320)
                stop = min(len(line), hit.end() + 500)
                focus = line[start:stop].strip()
                context = " ".join(
                    x
                    for x in (
                        spans[i - 1][-320:] if i else "",
                        focus,
                        spans[i + 1][:320] if i + 1 < len(spans) else "",
                    )
                    if x
                ).strip()
                yield dict(kind=kind, cue=hit[0], sentence=focus, context=context)
                break


def passages(events, when=None, limit=40):
    index = Index(active_at(events, when))
    seen = {e["origin"] for e in index.by_id.values() if "origin" in e}
    output = []
    for item in reversed(index.evidence):
        if item.get("grade") != "lead" or item["id"] in index.challenges or item["id"] in seen:
            continue

        def strength(part):
            cue = part["cue"].lower()
            direct = int(cue not in {"unresolved", "unsuccessful"})
            return (
                direct,
                int(" because " in part["sentence"].lower()),
                int(len(part["sentence"]) > 50),
            )

        first = max(excerpts(item["text"]), key=strength, default=None)
        if not first:
            continue
        text = first["context"]
        output.append(
            dict(
                id=item["id"],
                title=item["title"],
                date=item["date"],
                field=item["field"],
                source=item["source"],
                **first,
                suggestion=suggestion(text),
                needs=possible_requirements(text),
            )
        )
        if len(output) >= limit:
            break
    return output
