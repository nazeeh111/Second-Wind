"""Draw the France comparison from the verified display values using SVG."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render():
    data = json.loads((ROOT / "secondwind/data/four.json").read_text())[0]
    ref = data["original"]["target"]
    rows = [
        *zip(data["methods"], data["singles"], strict=True),
        ("Four together", data["original"]["measured"]),
    ]
    parts = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="564" viewBox="0 0 1060 564" role="img" aria-labelledby="name caption">
<title id="name">A fifth forecast unlocked a solution requiring four methods</title>
<desc id="caption">France, November 8 to December 5, 2015. All individuals miss at least one reference limit. A fixed blend of DNN 1, 2, 3 and LEAR 56 is below both. Positive numbers mean excess mean absolute error.</desc>
<rect width="1060" height="564" rx="12" fill="#f6f8fb"/>
<g font-family="system-ui, sans-serif" fill="#172132">
<text x="40" y="52" font-size="31" font-weight="600">The method that missed both limits helped.</text>
<text x="40" y="88" font-size="21" fill="#465874">France · 672 archived hours · 8 Nov – 5 Dec 2015</text>
<g font-size="21" font-weight="500">
<text x="40" y="144">Forecast</text>
<text x="426" y="144" text-anchor="middle">First 12 hours</text>
<text x="827" y="144" text-anchor="middle">Last 12 hours</text>
</g>
<rect x="24" width="1012" y="407" height="50" rx="5" fill="#e1ecff"/>
<path d="M40 158 H1020 M40 355 H1020" stroke="#c6cfdd"/>
<path d="M365 158 V456 M760 158 V456" stroke="#6e7989" stroke-dasharray="4 4"/>
"""
    ]
    for i, (method, errors) in enumerate(rows):
        y = 187 + 49 * i
        weight = 600 if i == 5 else 400
        parts.append(
            f'<text x="40" y="{y + 7}" font-size="21" font-weight="{weight}">{method}</text>'
        )
        for j, axis in enumerate((365, 760)):
            gap = errors[j] - ref[j]
            color = "#1e63b4" if gap < 0 else "#a24b1a"
            width = max(1, abs(gap) * 145)
            left = axis - width if gap < 0 else axis
            parts.append(
                f'<rect x="{left:.3f}" y="{y - 8}" width="{width:.3f}" height="16" fill="{color}"/>'
            )
            parts.append(
                f'<text x="{axis + 250}" y="{y + 7}" text-anchor="end" font-family="ui-monospace, monospace" font-size="21" fill="{color}">{gap:+.4f}</text>'
            )
    parts.append("""<g fill="#3f5066" font-size="20">
<text x="40" y="500">Mean absolute error minus the LEAR ensemble limit in each half of the day.</text>
<text x="40" y="532">A negative value passes. No blend of three of the five passes both.</text>
</g></g></svg>""")
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    path = ROOT / "docs/four.svg"
    raw = render()
    if path.exists() and path.read_text() != raw:
        raise ValueError("The saved chart differs. Rebuild in a fresh directory.")
    if not path.exists():
        with path.open("x") as file:
            file.write(raw)
    print("Verified chart", path.name)
