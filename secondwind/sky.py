"""Check supplied transit times against sparse archival magnitudes.

We condition on the actual observing calendar. Rotating a fixed-duration window through
one period changes its membership at a finite set of edges. Comparing entire intervals
eliminates Monte Carlo error, even when a qualifying interval is very narrow.
"""

from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from math import sqrt
from statistics import fmean, median

from .schema import check, number, string

DAY = 1_000_000_000  # date precision, 0.0864 ms per tick
MAG = 1_000_000
LIMIT = 400
RULE = "transit-box-1"


def _ticks(x, scale):
    number(x)
    v = Decimal(str(x)) * scale
    check(
        v == v.to_integral_value(), "Use dates to at most 9 decimals and magnitudes to at most 6."
    )
    return int(v)


def check_light(light):
    check(
        isinstance(light, dict) and set(light) == {"target", "band", "points"},
        "Provide a target, band and time series.",
    )
    string(light["target"], "a target ID", 100)
    string(light["band"], "a photometric band", 60)
    points = light["points"]
    check(
        isinstance(points, list) and 12 <= len(points) <= LIMIT,
        f"Use 12 to {LIMIT} time-ordered samples from one photometric band.",
    )
    prev = 0
    for row in points:
        check(
            isinstance(row, list) and len(row) == 2, "Each observation needs a BJD and magnitude."
        )
        t, mag = _ticks(row[0], DAY), _ticks(row[1], MAG)
        check(
            1_800_000 * DAY <= t <= 3_000_000 * DAY and t > prev, "Use increasing full BJD dates."
        )
        check(abs(mag) <= 100 * MAG, "Supply stellar magnitudes, in mag.")
        prev = t


def check_orbit(orbit):
    check(
        isinstance(orbit, dict) and set(orbit) == {"target", "epoch", "period", "duration"},
        "Use a target ID and one complete timing solution in days.",
    )
    string(orbit["target"], "a target ID", 100)
    t, p, d = [_ticks(orbit[k], DAY) for k in ("epoch", "period", "duration")]
    check(1_800_000 * DAY <= t <= 3_000_000 * DAY, "Use full BJD for the transit center.")
    check(DAY // 10 <= p <= DAY * 10_000, "Use a period between 0.1 and 10,000 days.")
    check(DAY // 100_000 <= d < p, "Use a positive transit duration shorter than the period.")


def _residuals(mags):
    # Work in integer micro-magnitudes. Twice the median of integer samples is exact.
    center2 = int(median(mags) * 2)
    delta = [2 * x - center2 for x in mags]
    # Four times MAD is integral, even for an even number of samples.
    mad4 = max(4, int(2 * median([abs(x) for x in delta])))
    cap = 3 * 14826 * mad4
    return [max(-cap, min(cap, x * 20000)) for x in delta]


def _score(groups):
    # A positive score means fainter than usual. Signed squares allow exact comparison
    # and preserve ties since the mapping x -> x * abs(x) is strictly increasing.
    total = sum(Fraction(sum(values), len(values)) for values in groups.values())
    return total * abs(total) / len(groups)


def _windows(times, mags, epoch, period, duration):
    weights = _residuals(mags)
    # Half-tick units for the two boundaries. Test interval midpoints in quarter ticks.
    period2 = 2 * period
    deltas = [2 * (time - epoch) for time in times]
    boundaries = sorted(
        {0, period2} | {(dt + edge) % period2 for dt in deltas for edge in (-duration, duration)}
    )

    def measure(shift4):
        grouped = defaultdict(list)
        indices = []
        for i, dt in enumerate(deltas):
            cycle, folded = divmod(2 * dt - shift4 + period2, 2 * period2)
            if -2 * duration <= folded - period2 < 2 * duration:
                grouped[cycle].append(weights[i])
                indices.append(i)
        enough = len(indices) >= 3 and len(grouped) >= 2
        return (_score(grouped) if enough else None), indices, len(grouped)

    value, indices, visits = measure(0)
    intervals = [(a, b, measure(a + b)[0]) for a, b in zip(boundaries, boundaries[1:])]
    return value, indices, visits, intervals


def analyse(light, orbit):
    """Screen one matching observation–orbit pair. An orbit is never estimated here."""
    check_light(light)
    check_orbit(orbit)
    check(light["target"] == orbit["target"], "The timing solution belongs to a different target.")
    times = [_ticks(t, DAY) for t, _ in light["points"]]
    mags = [_ticks(v, MAG) for _, v in light["points"]]
    epoch, period, duration = [_ticks(orbit[k], DAY) for k in ("epoch", "period", "duration")]
    value, indices, visits, intervals = _windows(times, mags, epoch, period, duration)
    widths = defaultdict(int)
    for lo, hi, score in intervals:
        if score is not None:
            widths[score] += hi - lo
    covered = sum(widths.values())
    tails = {}
    cumulative = 0
    for score in sorted(widths, reverse=True):
        cumulative += widths[score]
        tails[score] = cumulative

    def passes(score):
        return score is not None and score > 0 and covered > 0 and 20 * tails[score] <= covered

    # For offsets of +/- 5 minutes, multiplying by 288 gives integer endpoints in the
    # same units. The minimum period accepted by check_orbit is longer than the band.
    p2 = 2 * period
    radius = 2 * DAY
    good = 0
    for lo, hi, score in intervals:
        if passes(score):
            for offset in (0, -p2):
                a = max(-radius, 288 * (lo + offset))
                b = min(radius, 288 * (hi + offset))
                good += max(0, b - a)
    membership = set(indices)
    inside = [mags[i] for i in indices]
    outside = [v for i, v in enumerate(mags) if i not in membership]
    depth = (fmean(inside) - fmean(outside)) * 1000 / MAG if inside and outside else None
    shifts = [divmod(2 * (t - epoch) + period, p2) for t in times]
    margin = min(abs(abs(rem - period) - duration) for _, rem in shifts) * 86400 / (2 * DAY)
    max_cycles = max(abs(n) for n, _ in shifts)
    tail = tails[value] / covered if value is not None and covered else None
    score_mmag = None
    if value is not None:
        score_mmag = sqrt(float(abs(value))) * (1 if value >= 0 else -1) / (40_000 * MAG / 1000)
    return {
        "method": RULE,
        "verdict": "pass" if passes(value) else "insufficient" if tail is None else "miss",
        "points": len(times),
        "indices": indices,
        "visits": visits,
        "coverage": round(covered / p2, 10),
        "tail": round(tail, 10) if tail is not None else None,
        "depth_mmag": round(depth, 5) if depth is not None else None,
        "score": round(score_mmag, 6) if score_mmag is not None else None,
        "robust5": round(good / (2 * radius), 10),
        "edge_seconds": round(margin, 5),
        "period_margin_seconds": round(margin / (1 + max_cycles), 8),
        "segments": len(intervals),
    }
