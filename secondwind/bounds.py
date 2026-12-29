"""Outer and inner time windows for a linear clock with bounded input errors."""

from bisect import bisect_left, bisect_right
from fractions import Fraction
from math import ceil, floor

from .schema import check, number
from .sky import check_light, check_orbit

PARAMS = ("epoch", "period", "duration")


def exact(value):
    number(value)
    return Fraction(str(value))


def separate(light, fixed, model, errors, multiple=1, offset_minutes=0):
    """Compare a fixed recipe to a whole box of possible alternatives in the same frame."""
    check_light(light)
    check_orbit(fixed)
    check_orbit(model)
    check(light["target"] == fixed["target"] == model["target"], "Match one stellar target.")
    check(
        isinstance(errors, dict) and set(errors) == set(PARAMS),
        "Supply three clock errors in days.",
    )
    check(
        type(multiple) is int and 0 <= multiple <= 100,
        "Use a nonnegative error multiple up to 100.",
    )
    t, p, d = [exact(model[k]) for k in PARAMS]
    t0, p0, d0 = [exact(fixed[k]) for k in PARAMS]
    et, ep, ed = [exact(errors[k]) for k in PARAMS]
    spare = exact(offset_minutes)
    check(min(et, ep, ed, spare) >= 0, "Clock tolerances cannot be negative.")
    et, ep, ed = et * multiple + spare / 1440, ep * multiple, ed * multiple
    check(
        0 < d - ed and d + ed < p - ep,
        "The allowable durations must be positive and shorter than every period.",
    )
    times = [exact(r[0]) for r in light["points"]]
    lo, hi = times[0], times[-1]
    # If a possible window at cycle n meets the archive, then the minimum
    # period times |n| is no larger than this maximum possible distance.
    r = et + (d + ed) / 2
    bound = floor((max(abs(lo - t), abs(hi - t)) + r) / (p - ep))
    wide = r + bound * ep
    lower = ceil((lo - wide - t) / p)
    upper = floor((hi + wide - t) / p)
    check(upper - lower < 200000, "Narrow the date span or clock uncertainty.")
    closest = None
    tested = 0
    guaranteed, possible = set(), set()
    for n in range(lower, upper + 1):
        center = t + n * p
        jitter = et + abs(n) * ep
        radius = jitter + (d + ed) / 2
        if center - radius > hi or center + radius < lo:
            continue
        tested += 1
        k = round((center - t0) / p0)
        separation = abs(center - (t0 + k * p0)) - radius - d0 / 2
        if closest is None or separation < closest[0]:
            closest = (separation, n, k)
        possible.update(
            range(bisect_left(times, center - radius), bisect_right(times, center + radius))
        )
        narrow = (d - ed) / 2 - jitter
        if narrow > 0:
            guaranteed.update(
                range(bisect_right(times, center - narrow), bisect_left(times, center + narrow))
            )
    return dict(
        multiple=multiple,
        offset_minutes=offset_minutes,
        checked_windows=tested,
        conservative_minimum_gap_hours=float(closest[0] * 24) if closest else None,
        cycles=list(closest[1:]) if closest else None,
        disjoint=bool(closest and closest[0] > 0),
        could_include=sorted(possible),
        must_include=sorted(guaranteed),
    )
