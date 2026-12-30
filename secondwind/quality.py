"""Advisory panel diagnostics. They never change the proof or ordering."""

from .partial import plain


def warnings(table):
    """Flag possible leakage, duplicate estimates and near-constant columns."""
    if len(table.rows) < 20:
        return []
    seen = {tuple(r.observed for r in table.rows): "the observations"}
    if table.target == "reference":
        seen.setdefault(tuple(r.target for r in table.rows), "the reference")
    messages = []
    for i, name in enumerate(table.methods):
        entrant = i == len(table.methods) - 1
        subset = [r for r in table.rows if not entrant or r.fixed]
        n = len(subset)
        if n < 20:
            continue
        vals = tuple(r.trial[0] if entrant else r.old[i] for r in subset)
        if n == len(table.rows):
            if vals in seen:
                messages.append(
                    f"{name} exactly matches {seen[vals]}. Check the columns."
                )
                continue
            seen[vals] = name
        y = [r.observed for r in subset]
        ordered = sorted(vals)
        trim = n // 100
        width = ordered[n - 1 - trim] - ordered[trim]
        if width * 10000 <= max(y) - min(y):
            messages.append(
                f"{name} spans only {plain(width)} across the middle {n - 2 * trim} "
                f"of {n} known values. Check the source and units."
            )
    return messages
