"""Keep direct matches, analogies and potential quantitative evidence in independent lists."""

from collections import defaultdict
from math import sqrt
import re

from .language import Reader, describe, dot, match, original_terms, topic, tokens
from .schema import UNITS, compare, routes, measurement


# Numeric mentions are pointers to inspect. They never become offers by themselves.
ALIASES = {
    "clock_skew": (
        "timing skew",
        "clock synchronization",
        "clock offset",
        "synchronization error",
        "timing jitter",
    ),
    "latency": ("response time", "processing delay", "end to end delay", "round trip time"),
    "power": ("power draw", "dissipation", "consumption"),
    "packet_size": ("packet length", "payload", "wire size", "encoded length", "packet"),
    "power_retention": ("retained", "retention", "output retained", "remaining power"),
    "efficiency": ("conversion efficiency", "pce", "module efficiency"),
    "filter_length": ("cavity length", "long filter cavity"),
    "sample_rate": ("sampling frequency", "sample rate", "sampling rate", "samples per second"),
    "rotation_frequency": ("rotation frequency", "rotation at"),
    "area": ("surface area", "module area"),
}
UNITS_RE = "|".join(
    map(
        re.escape,
        sorted(
            [*UNITS, "dB", "deg", "Pa", "bar", "°C", "cycles", "count", "words"],
            key=lambda x: (-len(x), x),
        ),
    )
)
NUMBER = r"[+−-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
MENTION = re.compile(
    r"(?<![\w/.,])(?P<first>" + NUMBER + r")"
    r"(?:\s*(?:–|—|to|\.\.)\s*(?P<last>" + NUMBER + r"))?"
    r"\s*(?P<unit>" + UNITS_RE + r")(?![\w/²³])"
)
OP = r"(?P<op><=|>=|≤|≥|at least|no less than|up to|at most|no more than|maximum of|minimum of)"
POLARITY = re.compile(OP + r"\s*$", re.I)
NEGATIVE = re.compile(
    r"\b(not|cannot|couldn.t|never|failed|goal|target|designed to|predicted|expected|simulated|assum\w*)\b",
    re.I,
)


def _float(raw):
    v = float(raw.replace("−", "-"))
    return int(v) if abs(v) <= 1e18 and v.is_integer() else v


def quantities(text):
    found = []
    for m in MENTION.finditer(text):
        if len(found) >= 30:
            break
        before = text[max(m.start() - 95, 0) : m.start()]
        after = text[m.end() : m.end() + 70]
        # Reject unsupported uncertainty notations and compound units. Preserve the
        # surrounding sentence for the researcher, including qualifiers.
        if re.search(r"(?:±|\+/-|\d\s*-|\d\s*to|\d,|[.][.])\s*$", before) or re.match(
            r"\s*(?:/|per\b|±|\+/-|\^)", after
        ):
            continue
        first = _float(m["first"])
        value = first if not m["last"] else [first, _float(m["last"])]
        before = re.split(r"(?<=[.!?;])\s+|[\n]", before)[-1]
        context = before + text[m.start() : m.end()] + re.split(r"(?<=[.!?;])\s+|[\n]", after)[0]
        found.append(
            dict(
                span=m.group(0),
                value=value,
                unit=m["unit"],
                context=context.strip(),
                flagged=bool(NEGATIVE.search(context)),
                prefix=before,
            )
        )
    return found


def possible_requirements(text):
    """Limited authoring aid for explicit inequalities, always reviewed before storage."""
    result = []
    for q in quantities(text):
        boundary = POLARITY.search(q["prefix"])
        if not boundary or isinstance(q["value"], list):
            continue
        left = q["prefix"][: boundary.start()].strip(" \t:=-")
        left = re.split(
            r"\b(?:and|or|with|for|require|needs?|want|target|the)\b|[,;]", left, flags=re.I
        )[-1]
        left = re.sub(
            r"\b(?:is|of|must|should|shall|be|stay|reach|remain|to|needs|must be)\b",
            " ",
            left,
            flags=re.I,
        )
        metric = "_".join(re.findall(r"[a-z0-9]+", left.lower())[-4:])
        if not metric:
            continue
        op = (
            ">="
            if boundary["op"].casefold() in (">=", "≥", "at least", "no less than", "minimum of")
            else "<="
        )
        for key, phrases in ALIASES.items():
            if metric.replace("_", " ") in phrases:
                metric = key
        need = dict(metric=metric, op=op, value=q["value"], unit=q["unit"])
        try:
            measurement(need, True)
        except ValueError:
            continue
        if need not in result:
            result.append(need)
    return result[:5]


def scan_mentions(needs, mentions):
    out = []
    for need in needs:
        names = [need["metric"].replace("_", " "), *ALIASES.get(need["metric"], ())]
        for q in mentions:
            if not any(
                re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", q["context"], re.I)
                for name in names
            ):
                continue
            claim = {"metric": need["metric"], "value": q["value"], "unit": q["unit"]}
            try:
                measurement(claim, False)
            except ValueError:
                continue
            relation = compare({**need, "where": {}}, claim)
            if relation not in ("uncertain", "meets"):
                continue
            out.append(
                dict(
                    need=need,
                    span=q["span"],
                    context=q["context"],
                    cautioned=q["flagged"] or relation == "uncertain",
                )
            )
            break
    return out[:3]


class Finder(Reader):
    """Rank recalled language and exploratory mechanisms without pooling their scores."""

    # Keep cross-project feedback out of direct search. The optional pooled
    # setting reproduces the transfer comparison in lab.experience.
    def __init__(self, index, *, share_feedback=False):
        self.share_feedback = share_feedback
        super().__init__(index)
        self._similarities = {}
        self.mentions = {
            item["id"]: quantities(topic(item))
            for item in index.evidence
            if item["id"] in self.items and item.get("grade") == "lead"
        }

    def _similarity(self, left, right):
        # The table exists only for the current evidence snapshot. Different projects
        # share the same source-to-source comparisons.
        pair = (left, right)
        if pair not in self._similarities:
            if len(self._similarities) >= 65536:
                self._similarities.clear()
            self._similarities[pair] = dot(self.items[left][0], self.items[right][0])
        return self._similarities[pair]

    def learn(self, reports):
        """Rebuild the evidence behind transferable associations on every snapshot.

        A recorded success can only teach from a source necessary across every passing
        path we enumerated. No prediction or prior recommendation can teach itself.
        """
        active = self.index.by_id
        self.examples = []
        latest = {}
        for event in active.values():
            if event["type"] == "review":
                latest[event["idea"], event["target"]] = event
        for (project, target), vote in latest.items():
            if (
                project in self.items
                and target in self.items
                and project not in self.index.challenges
            ):
                self.examples.append(
                    (project, target, 1 if vote["useful"] else -1, [vote["id"]], "review")
                )
        for report in reports:
            project = report["idea"]["id"]
            if (
                "photometry" in report["idea"]
                or report["bounded"]
                or report["status"] != "passed"
                or len(report["plans"]) != report["plan_count"]
                or project in self.index.challenges
            ):
                continue
            good = [p for p in report["plans"] if p["standing"] == "passed"]
            shared = set.intersection(*(set(p["ids"]) for p in good))
            receipts = sorted(
                {t["id"] for p in good for t in p["trials"] if t["verdict"] == "pass"}
            )
            for target in sorted(shared):
                if (
                    (project, target) in latest
                    or target not in self.items
                    or active[target]["type"] != "evidence"
                    or active[target].get("id", "").startswith("recheck.")
                ):
                    continue
                self.examples.append((project, target, 1, receipts, "trial"))
        return self

    def precedents(self, idea):
        left = self.items[idea["id"]][0]
        teachers = []
        for project, target, polarity, receipts, why in getattr(self, "examples", ()):
            if project == idea["id"] and why == "trial":
                continue
            older = self.items[project][0]
            contact = dot(left, older)
            if contact < 0.18 or (project != idea["id"] and len(left.keys() & older.keys()) < 2):
                continue
            teachers.append((project, target, polarity * contact, receipts, why))
        return teachers

    def find(self, idea, limit=5):
        q = idea["id"]
        left = self.items[q]
        source = topic(idea)
        teachers = [
            (t, (1 if useful else -1) * (1 if q == a else dot(left[0], self.items[a][0])))
            for a, t, useful in self.teachers
            if a not in self.index.challenges and (self.share_feedback or q == a)
        ]
        direct, remote, observations, transfers = [], [], [], []
        precedents = self.precedents(idea)
        needs = []
        for path in routes(idea):
            for n in path:
                if n not in needs:
                    needs.append(n)
        for item in self.index.evidence:
            key = item["id"]
            if key not in self.items or self.index.reviews.get((q, key)) is False:
                continue
            if (
                "photometry" in idea
                and "orbit" in item
                and idea["photometry"]["target"] != item["orbit"]["target"]
            ):
                continue
            right = self.items[key]
            combined, role, overlap = match(left, right)
            literal = dot(left[0], right[0])
            semantic = combined - literal
            support = sum(w * self._similarity(key, t) for t, w in teachers)
            update = 0.42 * support / (1 + abs(support))
            kept = self.index.reviews.get((q, key), False)
            entry = dict(
                id=key,
                title=item["title"],
                date=item["date"],
                role=role,
                terms=original_terms(source, overlap),
                review=kept,
                field=item["field"],
                learned=round(update, 4),
                cross_field=item["field"].casefold() != idea["field"].casefold(),
                source=item["source"],
                text=item["text"],
                grade=item["grade"],
            )
            if kept or (overlap and literal + update > 0):
                direct.append(dict(entry, score=round(literal + update, 6), kind="direct"))
            if role and semantic + update >= 0.18 and entry["cross_field"]:
                remote.append(dict(entry, score=round(semantic + update, 6), kind="analogy"))
            if not kept and precedents:
                # Leave a distinct list for cases where symptoms and the candidate
                # evidence do not share words. A positive link never closes a gate.
                votes = []
                for project, old, w, receipts, kind in precedents:
                    if key == old and q == project:
                        continue
                    previous = self.items[old][0]
                    similarity = self._similarity(old, key)
                    if similarity < 0.18 or (
                        old != key and len(previous.keys() & right[0].keys()) < 2
                    ):
                        continue
                    votes.append((w * similarity, project, old, receipts, kind))
                if votes and sum(v[0] for v in votes) >= 0.13:
                    support, origin, prior, receipts, why = max(votes)
                    transfers.append(
                        dict(
                            entry,
                            kind="experience",
                            score=round(sum(v[0] for v in votes), 6),
                            from_idea=origin,
                            from_evidence=prior,
                            receipts=receipts,
                            reason=why,
                        )
                    )
            if self.mentions.get(key) and needs:
                cues = scan_mentions(needs, self.mentions[key])
                if cues:
                    observations.append(
                        dict(entry, kind="mention", mentions=cues, score=round(literal + update, 6))
                    )

        def order(entry):
            return not entry["review"], -entry["score"], entry["id"]

        transfers.sort(key=order)
        direct.sort(key=order)
        remote.sort(key=order)
        observations.sort(key=lambda e: (all(c["cautioned"] for c in e["mentions"]), order(e)))
        direct = direct[:limit]
        taken = {e["id"] for e in direct}
        experience = [e for e in transfers if e["id"] not in taken][:3]
        taken.update(e["id"] for e in experience)
        analogies = [e for e in remote if e["id"] not in taken][:3]
        return dict(
            leads=direct, analogies=analogies, experience=experience, mentions=observations[:3]
        )
