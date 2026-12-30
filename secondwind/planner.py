"""Find small, grounded sets of evidence. Scores cannot enter this module."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .schema import aggregate, compare, day, routes


def active_at(events, as_of=None, *, include_withdrawals=False):
    """Undo by appending. A later withdrawal of a withdrawal restores the original."""
    when = day(as_of) if as_of else date.today().isoformat()
    revoked = set()
    active = []
    for item in reversed(events):
        if item["date"] > when or item["id"] in revoked or item.get("until", when) < when:
            continue
        if item["type"] == "withdraw":
            revoked.add(item["target"])
            if include_withdrawals:
                active.append(item)
        else:
            active.append(item)
    # Reviewed facts keep a live reference to the paper. The schema requires
    # one earlier lead, so this relation cannot form chains or cycles.
    leads = {e["id"] for e in active if e.get("grade") == "lead"}
    leads.difference_update(e["target"] for e in active if e["type"] == "challenge")
    parents = {e["id"] for e in active if "screen" in e}
    parents.difference_update(e["target"] for e in active if e["type"] == "challenge")
    return [e for e in reversed(active)
            if ("from_lead" not in e or e["from_lead"] in leads)
            and ("replication" not in e or e["replication"]["parent"] in parents)]


@dataclass(frozen=True)
class State:
    ids: frozenset = frozenset()
    edges: tuple = ()
    groups: tuple = ()
    gaps: tuple = ()


class SearchLimit(Exception):
    pass


class Index:
    def __init__(self, records):
        self.challenges = defaultdict(list)
        self.trials = defaultdict(list)
        self.by_metric = defaultdict(list)
        self.by_id = {i["id"]: i for i in records}
        self.evidence = []
        self.reviews = {}
        for item in records:
            t = item["type"]
            if t == "challenge" and item["target"] in self.by_id:
                self.challenges[item["target"]].append(item)
            if t == "trial":
                self.trials[item["idea"]].append(item)
            if t == "evidence":
                self.evidence.append(item)
                for m in sorted({o["metric"] for o in item.get("offers", [])}):
                    self.by_metric[m].append(item)
            if t == "idea" and item.get("salvage"):
                donor = dict(item, offers=item["salvage"])
                for m in sorted({o["metric"] for o in item["salvage"]}):
                    self.by_metric[m].append(donor)
            if t == "review" and {item["idea"], item["target"]} <= self.by_id.keys():
                self.reviews[item["idea"], item["target"]] = item["useful"]

    def candidates(self, need):
        candidates = self.by_metric[need["metric"]]
        # A passing and a failing measurement of the SAME system under the SAME
        # recorded conditions create a dispute. Keep both results until adjudication.
        outcomes = defaultdict(set)
        for item in candidates:
            if "system" in item and item["id"] not in self.challenges:
                for value in item["offers"]:
                    res = compare(need, value)
                    if res in ("meets", "miss"):
                        ctx = tuple(sorted(value.get("where", {}).items()))
                        outcomes[item["system"], ctx].add(res)
        for item in candidates:
            if item["id"] in self.challenges:
                yield item, "challenged", None
                continue
            result = aggregate(need, item["offers"])
            same_metric = [o for o in item["offers"] if o["metric"] == need["metric"]]
            matches = [o for o in same_metric if compare(need, o) == result]
            if result == "meets" and "system" in item:
                if any(
                    "miss" in outcomes[item["system"], tuple(sorted(v.get("where", {}).items()))]
                    for v in matches
                ):
                    result = "conflicting measurements"
            if result == "missing":
                result = (
                    "unit" if any(compare(need, o) == "unit" for o in same_metric) else "context"
                )
            yield item, result, (matches or same_metric)[0]


class Search:
    """Backward chaining with explicit witnesses and no closed-world assumption."""

    def __init__(self, index, idea, limit=12000):
        self.index = index
        self.idea = idea
        self.left = limit
        self.issues = []
        self.candidates = {}

    def spend(self):
        self.left -= 1
        if self.left < 0:
            raise SearchLimit

    def options(self, n):
        key = (
            n["metric"],
            n["unit"],
            n["op"],
            n["value"],
            tuple(sorted(n.get("where", {}).items())),
        )
        if key not in self.candidates:
            rows = []
            for obj, status, offer in self.index.candidates(n):
                self.spend()
                rows.append((obj, status, offer))
            self.candidates[key] = rows
        return self.candidates[key]

    def obstacle(self, owner, need, key, reason, offer=None):
        if len(self.issues) < 60:
            row = dict(owner=owner, need=need, id=key, reason=reason, offer=offer)
            if row not in self.issues:
                self.issues.append(row)

    def satisfy(self, owner, need, state, ancestors):
        rows = self.options(need)
        if not rows:
            self.obstacle(owner, need, None, "missing")
        for item, result, offer in rows:
            self.spend()
            key = item["id"]
            if key == self.idea["id"]:
                continue
            if result != "meets":
                self.obstacle(owner, need, key, result, offer)
                continue
            if key in ancestors:
                self.obstacle(owner, need, key, "cycle", offer)
                continue
            if (
                key in self.idea.get("excludes", [])
                or self.idea["id"] in item.get("excludes", [])
                or set(item.get("excludes", [])) & state.ids
                or any(key in self.index.by_id[i].get("excludes", []) for i in state.ids)
            ):
                self.obstacle(owner, need, key, "incompatible", offer)
                continue
            groups = dict(state.groups)
            if "same" in need:
                group = (owner, need["same"])
                system = item.get("system", key)
                if groups.setdefault(group, system) != system:
                    self.obstacle(owner, need, key, "different system", offer)
                    continue
            edge = dict(owner=owner, need=need, id=key, offer=offer)
            nxt = State(state.ids | {key}, state.edges + (edge,), tuple(groups.items()), state.gaps)
            if key in state.ids or not item.get("requires"):
                yield nxt
            elif len(ancestors) >= 16:
                raise SearchLimit
            else:
                yield from self.join(key, item["requires"], nxt, ancestors | {key})

    def join(self, owner, goals, state, ancestors):
        if not goals:
            yield state
            return
        for nxt in self.satisfy(owner, goals[0], state, ancestors):
            yield from self.join(owner, goals[1:], nxt, ancestors)

    def partial(self, route, state):
        # A partial explanation may omit top-level needs, never component prerequisites.
        if not route:
            yield state
            return
        self.spend()
        for nxt in self.satisfy(self.idea["id"], route[0], state, frozenset()):
            yield from self.partial(route[1:], nxt)
        yield from self.partial(
            route[1:], State(state.ids, state.edges, state.groups, state.gaps + (route[0],))
        )

    def run(self):
        idea = self.idea
        paths = [r for r in routes(idea) if r]
        witnesses, bounded = [], False
        best = None
        trials = self.index.trials[idea["id"]]
        historical = {frozenset(t["using"]) for t in trials}
        distinct = len(paths) > 1 and not idea.get("accept")

        def comparable(a, b):
            return not distinct or a == b

        try:
            for j, route in enumerate(paths):
                for s in self.join(idea["id"], route, State(), frozenset()):
                    if any(
                        comparable(r, j)
                        and (
                            earlier.ids == s.ids or earlier.ids < s.ids and s.ids not in historical
                        )
                        for r, earlier in witnesses
                    ):
                        continue
                    witnesses = [
                        (r, old)
                        for r, old in witnesses
                        if not comparable(r, j) or old.ids in historical or not s.ids < old.ids
                    ]
                    witnesses.append((j, s))
            if not witnesses:
                for j, route in enumerate(paths):
                    for s in self.partial(route, State()):
                        cost = (
                            len(s.gaps),
                            -len(route) + len(s.gaps),
                            len(s.ids),
                            j,
                            sorted(s.ids),
                        )
                        if best is None or cost < best[0]:
                            best = cost, j, s
        except SearchLimit:
            bounded = True
        witnesses.sort(key=lambda row: (len(row[1].ids), sorted(row[1].ids), row[0]))
        trials = self.index.trials[idea["id"]]
        plans = []
        for route, state in witnesses:
            relevant = [
                t
                for t in trials
                if set(t["using"]) == state.ids and (not distinct or t.get("route", 0) == route)
            ]
            results = {t["verdict"] for t in relevant} - {"uncertain"}
            if len(results) > 1 or any(t["id"] in self.index.challenges for t in relevant):
                standing = "disputed"
            elif "fail" in results:
                standing = "failed"
            elif "pass" in results:
                standing = "passed"
            else:
                standing = "testable"
            plans.append(
                dict(
                    route=route,
                    ids=sorted(state.ids),
                    proof=list(state.edges),
                    standing=standing,
                    trials=relevant,
                )
            )
        order = ["passed", "testable", "disputed", "failed"]
        plans.sort(key=lambda row: order.index(row["standing"]))
        covered = []
        if plans:
            status = plans[0]["standing"]
            if bounded and status in ("disputed", "failed"):
                status = "incomplete"
            usable = [set(p["ids"]) for p in plans if p["standing"] in ("passed", "testable")]
            if usable and not bounded:
                covered = sorted(set.intersection(*usable))
        elif not paths:
            status = "noted"
        elif bounded:
            status = "incomplete"
        elif any(row["reason"] == "conflicting measurements" for row in self.issues):
            status = "disputed"
        elif best and best[2].ids:
            status = "partial"
        else:
            status = "waiting"
        partial = (
            dict(
                ids=sorted(best[2].ids),
                route=best[1],
                proof=list(best[2].edges),
                gaps=list(best[2].gaps),
            )
            if best
            else None
        )
        return dict(
            idea=idea,
            status=status,
            bounded=bounded,
            plans=plans[:32],
            plan_count=len(plans),
            partial=partial,
            essential=covered,
            issues=self.issues,
            orphan_trials=[t["id"] for t in trials if not any(t in p["trials"] for p in plans)],
        )
