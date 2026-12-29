"""Check published WASP-18 b timing pairs, without any fit to the archived magnitudes."""

from decimal import Decimal as D
from .sky import inputs
from .photometry import ROOT
from secondwind.sky import analyse
import json

SOLUTIONS = (
    (
        "McDonald & Kerins (2018), full fit",
        "2457319.80197",
        "0.94145267",
        "https://arxiv.org/pdf/1803.06187#page=3",
    ),
    (
        "Patra et al. (2020)",
        "2458022.12523",
        "0.941452425",
        "https://doi.org/10.3847/1538-3881/ab7374",
    ),
    (
        "Deline et al. (2025)",
        "2458375.169847",
        "0.941452379",
        "https://arxiv.org/pdf/2505.01544#page=9",
    ),
)
HIP_EPOCH = D("2448436.2359")


def nearest(reference, t, p):
    cycles = int(((reference - t) / p).to_integral_value())
    midpoint = t + p * cycles
    return {
        "cycles": cycles,
        "epoch": float(midpoint),
        "offset_hours": float((midpoint - reference) * 24),
    }


def evaluate(strict):
    sample = next(x for x in inputs(strict) if x["light"]["target"] == "HIP 7562")
    light, original = sample["light"], sample["orbit"]
    t0, p0, dur = [D(str(original[k])) for k in ("epoch", "period", "duration")]
    hip = nearest(HIP_EPOCH, t0, p0)
    shift = abs(hip["cycles"]) * D(".000015") * 24
    out = {
        "duration_hours": float(dur * 24),
        "printed_at_hip_epoch": hip,
        "search_half_width_hours": float(shift),
        "comparisons": [],
    }
    for name, t, p, source in SOLUTIONS:
        t, p = D(t), D(p)
        align = nearest(t0, t, p)
        checks = {}
        for arm, (epoch, period) in {
            "base": (float(t0), float(p0)),
            "period": (float(t0), float(p)),
            "reference": (align["epoch"], float(p0)),
            "both": (float(t), float(p)),
        }.items():
            orbit = dict(original, epoch=epoch, period=period)
            checks[arm] = {"orbit": orbit, "result": analyse(light, orbit)}
        normalized = dict(original, epoch=align["epoch"], period=float(p))
        if analyse(light, normalized)["indices"] != checks["both"]["result"]["indices"]:
            raise ValueError("Changing only the orbit number changed sample membership.")
        out["comparisons"].append(
            dict(
                source=source,
                name=name,
                align=align,
                at_hip_epoch=nearest(HIP_EPOCH, t, p),
                checks=checks,
            )
        )
    return out


def run():
    reports = {
        label: evaluate(strict) for strict, label in [(False, "accepted"), (True, "flag_zero")]
    }
    (ROOT / "results" / "epoch.json").write_text(
        json.dumps(reports, indent=2, ensure_ascii=False) + "\n"
    )
    for label, data in reports.items():
        print(label, data["printed_at_hip_epoch"], data["search_half_width_hours"])
        for solution in data["comparisons"]:
            print(solution["name"], solution["align"], solution["at_hip_epoch"]["offset_hours"])
            for arm, row in solution["checks"].items():
                z = row["result"]
                print(
                    "  ",
                    arm,
                    len(z["indices"]),
                    z["visits"],
                    z["depth_mmag"],
                    z["tail"],
                    z["verdict"],
                )


if __name__ == "__main__":
    run()
