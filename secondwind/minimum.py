"""Find a minimum team, keeping the reasons every smaller one fails.

A failed subset need not be tried again. Its separating test also rules out
every subset drawn entirely from the methods which score strictly positive.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from .library import Finding, challenge_from, margins, solve_library
from .partners import Group
from .schema import check


def restrict(groups, ids):
    return tuple(Group(g.name, g.limit, tuple(g.errors[i] for i in ids)) for g in groups)


def extend(values, members, n):
    positions = dict(zip(members, values, strict=True))
    return tuple(positions.get(i, 0) for i in range(n))


def signed_test(groups, members, proof):
    n = len(groups[0].errors)
    all_terms = tuple((i, extend(mix, members, n), mass) for i, mix, mass in proof)
    test = challenge_from(groups, all_terms)
    values = test.scores(groups)
    check(all(values[i] > 0 for i in members), "Invalid rejection for these members.")
    return test, values


@dataclass(frozen=True)
class Minimum:
    finding: Finding
    members: tuple[int, ...]
    rejected: tuple
    attempts: int

    def record(self):
        result = self.finding
        return {
            "status": result.status,
            "members": list(self.members),
            "weights": list(result.weights) if result.weights else None,
            "blocked": self.rejected,
            "attempts": self.attempts,
        }


def minimum_team(groups, *, max_tests=384, max_members=None):
    """Search in size order. A result that exhausts its budget proves no minimum."""
    check(groups, "Supply observations to test.")
    n = len(groups[0].errors)
    check(1 <= n <= 16 and all(len(g.errors) == n for g in groups), "Use one to sixteen methods.")
    stop = n if max_members is None else min(n, max_members)
    check(1 <= stop <= n and 0 <= max_tests <= 4096, "Invalid search budget.")
    tests = []
    exclusions = []
    calls = 0

    def unknown():
        return Minimum(Finding("undecided", 0), (), tuple(tests), calls)

    for size in range(1, stop + 1):
        for members in combinations(range(n), size):
            bitset = sum(1 << i for i in members)
            if any(not bitset & required for required in exclusions):
                continue
            if calls >= max_tests:
                return unknown()
            result = solve_library(restrict(groups, members))
            calls += 1
            if result.status == "undecided":
                return unknown()
            if result.status == "feasible":
                check(
                    all(result.weights)
                    and min(margins(groups, extend(result.weights, members, n))) >= 0,
                    "Expected a verified, irreducible mixture.",
                )
                return Minimum(result, members, tuple(tests), calls)
            test, values = signed_test(groups, members, result.support)
            # To escape this test, every feasible set must include a member in mask.
            mask = sum(1 << i for i, value in enumerate(values) if value <= 0)
            tests.append((members, result.support))
            if not mask:
                full_support = tuple(
                    (i, extend(mix, members, n), weight) for i, mix, weight in result.support
                )
                blocked = Finding("blocked", result.steps, challenge=test, support=full_support)
                return Minimum(blocked, (), (tests[-1],), calls)
            exclusions.append(mask)
    return unknown()


def replay_proof(groups, record):
    """Verify a saved proof from the data, without optimizing or trusting scores."""
    n = len(groups[0].errors)
    check(1 <= n <= 16, "Unsupported library size.")
    status = record["status"]
    check(status in ("feasible", "blocked"), "No proof to replay.")

    def indices(ids):
        check(
            isinstance(ids, (tuple, list))
            and ids
            and all(type(i) is int and 0 <= i < n for i in ids)
            and sorted(set(ids)) == list(ids),
            "Bad method index.",
        )
        return tuple(ids)

    blocked = record["blocked"]
    check(
        isinstance(blocked, (tuple, list)) and len(blocked) <= 4096, "Unexpected number of tests."
    )
    masks = []
    bound = None
    for members, proof in blocked:
        members = indices(members)
        check(1 <= len(proof) <= len(members), "Unexpected number of signed terms.")
        test, values = signed_test(groups, members, proof)
        required = sum(1 << i for i, x in enumerate(values) if x <= 0)
        masks.append(required)
        if not required:
            bound = Fraction(min(values), test.divisor)
    if status == "blocked":
        check(
            bound and not record["members"] and record["weights"] is None,
            "No single separating test for the complete library.",
        )
        return {"status": status, "excess_at_least": str(bound)}
    members = indices(record["members"])
    w = record["weights"]
    check(
        len(w) == len(members) and all(type(k) is int and k > 0 for k in w),
        "Expected a positive weight for each member.",
    )
    measured = margins(groups, extend(w, members, n))
    check(min(measured) >= 0, "The proposed mixture exceeds the limit.")
    # Every smaller set lies inside some set of size k-1. Check that layer only.
    if len(members) > 1:
        for sub in combinations(range(n), len(members) - 1):
            bitset = sum(1 << i for i in sub)
            check(any(not bitset & m for m in masks), "An alternative has not been ruled out.")
    return {"status": status, "minimum": len(members), "group_margins": list(map(str, measured))}
