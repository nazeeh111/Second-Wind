"""Render the README figure only after recovering the certified geometry."""

from pathlib import Path

from secondwind.early import Problem
from secondwind.partial import SCALE, read_panel
from secondwind.regions import points, region
from secondwind.schema import check
from secondwind.thresholds import threshold

ROOT = Path(__file__).resolve().parents[1]


def svg():
    t = read_panel((ROOT / "examples/calibration.csv").read_text())
    p = Problem(t)
    band = threshold(p, 0)
    doc = region(t, ["A7", "B2"])
    corners = points(doc["guaranteed"])
    check(set(corners) == set(points(doc["possible"])), "Check the unsettled region.")

    def reading(which, side):
        return int(band[which][side]) // SCALE

    a, b = reading("guaranteed", "low"), reading("guaranteed", "high")
    check(
        (a, b, reading("possible", "low"), reading("possible", "high"))
        == (39, 49, 29, 51),
        "Changed thresholds.",
    )

    def x(v):
        return 88 + 18 * (v - 25)

    def y(v):
        return 400 - 122 * (v - 11)

    poly = " ".join(f"{x(u / SCALE)},{y(v / SCALE)}" for u, v in corners)
    check(
        set(poly.split()) == {"340,400", "556,400", "520,156", "160,156"},
        "Check the figure geometry.",
    )
    ylabels = "".join(
        f'<text x="69" y="{y(i) + 6}" text-anchor="end">{i}</text>'
        for i in range(11, 14)
    )
    xlabels = "".join(
        f'<path d="M{x(i)} 400v7" stroke="#687280"/><text x="{x(i)}" y="430" text-anchor="middle">{i}</text>'
        for i in [25, 29, 39, 49, 51, 55]
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 514" width="1120" height="514" role="img" aria-labelledby="title desc">
<title id="title">Which two laser readings can rescue a failed calibration?</title>
<desc id="desc">The warm case is horizontal, the cold case vertical. At 48 on the warm case, every cold value works. At 50, only readings up to 12 work. At 53, none work.</desc>
<defs>
  <pattern id="exclude" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#f5f7fa"/><path d="M0 9 9 0" stroke="#c6ccd5" stroke-width="1.4"/></pattern>
</defs>
<rect width="1120" height="514" fill="#f5f7fa" rx="12"/>
<g font-family="system-ui, -apple-system, sans-serif" fill="#161a21">
  <text x="42" y="54" font-weight="600" font-size="30">Which two readings can rescue a failed calibration?</text>
  <text x="43" y="88" font-size="18" fill="#525f70">The camera missed both targets. One set of shares must work in warm and cold conditions.</text>
  <rect x="88" y="156" width="540" height="244" fill="url(#exclude)"/>
  <polygon points="{poly}" fill="#d8e6fb"/>
  <rect x="{x(a)}" y="156" width="{x(b) - x(a)}" height="244" fill="#1d5fbf"/>
  <polygon points="{poly}" fill="none" stroke="#1d5fbf" stroke-width="2"/>
  <path d="M88 156v244h540" stroke="#707b89" stroke-width="1" fill="none"/>
  <g font-size="16" fill="#3d4857">{xlabels}{ylabels}</g>
  <g font-size="17" font-weight="500">
    <text x="88" y="137">Cold · B2</text><text x="628" y="466" text-anchor="end">Warm · A7</text>
    <text x="430" y="216" fill="#fff" text-anchor="middle">39 through 49</text>
    <text x="430" y="243" fill="#fff" text-anchor="middle">Skip B2</text>
  </g>
  <path d="M88 278H538V400" fill="none" stroke="#1b2535" stroke-dasharray="4 5"/>
  <circle cx="538" cy="278" r="6.5" stroke="#fff" stroke-width="2.5" fill="#141619"/>
  <text x="552" y="271" font-size="16" font-weight="600">50, 12</text>
  <path d="M670 130V458" stroke="#cbd1da"/>
  <g font-size="22" font-weight="600">
    <text x="710" y="162">A7 reads 48</text>
    <text x="710" y="275">A7 reads 50</text>
    <text x="710" y="388">A7 reads 53</text>
  </g>
  <g font-size="18" fill="#394557">
    <text x="710" y="193">Half camera and half laser will pass</text>
    <text x="710" y="219">for any B2 from 11 through 13.</text>
    <text x="710" y="306">Measure B2. At 12, a quarter camera</text>
    <text x="710" y="332">works. Anything higher rules it out.</text>
    <text x="710" y="419">Stop. Both methods read too high</text>
    <text x="710" y="445">on A7 for any blend to work.</text>
  </g>
  <rect x="88" y="457" width="16" height="13" fill="#d8e6fb" stroke="#1d5fbf"/>
  <text x="113" y="469" font-size="16">A blend works</text>
  <rect x="250" y="457" width="16" height="13" fill="url(#exclude)" stroke="#9aa4b1"/>
  <text x="275" y="469" font-size="16">No blend works</text>
</g>
</svg>
"""


if __name__ == "__main__":
    (ROOT / "docs/decision.svg").write_text(svg())
