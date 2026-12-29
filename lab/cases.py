"""Construct the example notebook from cited records and the measured first-retry audit."""

import json
from pathlib import Path

from secondwind.journal import inspect
from secondwind.schema import relate, validate

DATA = Path(__file__).resolve().parents[1] / "secondwind" / "data"
FRAUNHOFER = "https://www.ise.fraunhofer.de/en/press-media/"
PV2024 = (
    FRAUNHOFER
    + "press-releases/2024/oxford-pv-and-fraunhofer-ise-develop-full-sized-tandem-pv-module-with-record-efficiency-of-25-percent.html"
)
PV2025 = (
    FRAUNHOFER + "news/2025/scalable-path-to-produce-perovskite-silicon-tandem-solar-cells.html"
)
PV2026 = (
    FRAUNHOFER
    + "press-releases/2026/perovskite-silicon-solar-cells-meet-matrix-shingled-interconnection.html"
)
ARXIV = "https://arxiv.org/abs/"
NOW = "2026-12-28"


def fact(metric, value, unit, **where):
    return dict(metric=metric, value=value, unit=unit, where=where)


def need(metric, op, value, unit, same=None, **where):
    out = dict(fact(metric, value, unit, **where), op=op)
    if same:
        out["same"] = same
    return out


def idea(key, when, kind, title, field, observation, cause, rival, test, **kwargs):
    return dict(
        type="idea",
        id=key,
        date=when,
        title=title,
        kind=kind,
        field=field,
        observation=observation,
        cause=cause,
        rival=rival,
        test=test,
        **kwargs,
    )


def paper(key, when, title, field, text, source, *offers, **kwargs):
    return dict(
        type="evidence",
        id=key,
        date=when,
        title=title,
        field=field,
        text=text,
        source=source,
        grade="reported" if offers else "lead",
        offers=list(offers),
        **kwargs,
    )


def past():
    return [
        idea(
            "stars",
            "2005-07-01",
            "experiment",
            "Measure stars with gamma-ray telescopes",
            "Optical astronomy",
            "The Narrabri interferometer measured 32 bright stars. Work on this technique stopped in the 1970s.",
            "The rebuilt instrument needs large light collectors and aligned clocks. A timing error washes out the correlation between faint intensity fluctuations.",
            "Enough light may reach the instruments but correlated electronic noise could mimic a star.",
            "Compare delayed and correctly aligned intensity streams. Require two stellar diameters with at most 5% reported uncertainty.",
            source=ARXIV + "astro-ph/0507010",
            needs=[
                need("telescopes", ">=", 4, "count", "array", facility="VERITAS"),
                need("sample_rate", ">=", 200, "MS/s", "array", facility="VERITAS"),
                need("clock_skew", "<=", 200, "ps", "array", facility="VERITAS"),
            ],
            accept=[
                need("stars_resolved", ">=", 2, "count", method="intensity interferometry"),
                need("diameter_uncertainty", "<=", 5, "%", method="intensity interferometry"),
            ],
        ),
        paper(
            "four-dishes",
            "2007-10-03",
            "An array of four 12 m reflectors",
            "Gamma-ray astronomy",
            "Four telescopes entered service in Arizona for observations of very high energy gamma rays.",
            ARXIV + "0709.3654",
            fact("telescopes", 4, "count", facility="VERITAS"),
            system="veritas",
        ),
        paper(
            "white-rabbit",
            "2009-12-31",
            "White Rabbit timing over Ethernet",
            "Particle accelerators",
            "A timing network for synchronized clocks at research facilities. The accelerator design motivates a transfer test. The source alone gives no measurement on the telescope array.",
            "https://proceedings.jacow.org/icalepcs2009/papers/tuc004.pdf",
        ),
        paper(
            "light-array",
            "2012-07-03",
            "Long-baseline optical imaging with air Cherenkov arrays",
            "Interferometry",
            "Electronic delay tracking and digital correlation can combine large collectors without carrying an optical beam between stations.",
            ARXIV + "1207.0808",
        ),
        paper(
            "filter-proposal",
            "2013-05-07",
            "A practical filter cavity for squeezed light",
            "Optics",
            "A frequency dependent rotation of the squeezed quadrature could reduce the tradeoff between photon shot noise and radiation pressure.",
            ARXIV + "1305.1599",
        ),
        paper(
            "planes-paper",
            "2015-09-16",
            "Bit transposition in radio astronomy",
            "Radio astronomy",
            "Bitshuffle reorganizes samples before compression. The CHIME pipeline also rounds its inputs, so its full result cannot certify a lossless device payload.",
            ARXIV + "1503.00638",
        ),
        paper(
            "fiber",
            "2017-07-07",
            "An observatory shares a clock over fiber",
            "Radio astronomy",
            "A stabilized optical connection synchronizes a radio station with a remote reference. Check residual jitter on the actual link before applying it to another station.",
            ARXIV + "1703.09479",
        ),
        paper(
            "sprintz",
            "2018-08-07",
            "Sprintz for sensor time series",
            "Embedded systems",
            "Time series compression for small devices combines prediction, integer coding and block packing. Header costs and signal statistics determine whether a given packet fits.",
            ARXIV + "1808.02515",
        ),
        paper(
            "occultation",
            "2019-04-12",
            "A similar result from an asteroid shadow",
            "Optical astronomy",
            "Occultation photometry measured stellar diameters. This uses a different physical observable from intensity interferometry.",
            ARXIV + "1904.06324",
            fact("stars_resolved", 2, "count", method="asteroid occultation"),
        ),
        paper(
            "veritas-readout",
            "2019-08-08",
            "Continuous readout and clock alignment",
            "Instrumentation",
            "VERITAS reported 250 million samples per second and synchronization below 100 ps in the abstract. The interval includes 100 ps. The separate clock distribution specification below 200 ps RMS is a different quantity.",
            ARXIV + "1908.03095",
            fact("sample_rate", 250, "MS/s", facility="VERITAS"),
            fact("clock_skew", [0, 100], "ps", facility="VERITAS"),
            system="veritas",
        ),
        idea(
            "squeeze",
            "2020-03-26",
            "question",
            "Reduce quantum noise across the band",
            "Gravitational waves",
            "Squeezed light improved the upper band at LIGO. At low frequency, radiation pressure on the mirrors limited sensitivity.",
            "The useful quadrature changes with frequency. A low-loss cavity could rotate the squeezed field across the band.",
            "A rotation on the laboratory bench may come with excess optical loss at the observatory.",
            "Measure detector noise with squeezing on and off. Check the gain near 1 kHz and the resulting range at lower frequencies.",
            source=ARXIV + "2003.13443",
            needs=[
                need("rotation_frequency", "<=", 50, "Hz", setup="prototype"),
                need("filter_length", ">=", 300, "m", setup="full detector"),
            ],
            accept=[
                need("noise_reduction", ">=", 4, "dB", frequency="near 1 kHz"),
                need("range_gain", ">=", 15, "%", baseline="no squeezing"),
            ],
        ),
        paper(
            "bench",
            "2020-03-26",
            "A 16 m prototype rotates at 30 Hz",
            "Quantum optics",
            "The bench test demonstrated frequency dependent squeezed quadrature rotation. Its geometry cannot stand in for the installed detector.",
            ARXIV + "2003.13443",
            fact("rotation_frequency", 30, "Hz", setup="prototype"),
            fact("filter_length", 16, "m", setup="prototype"),
        ),
        dict(
            type="trial",
            id="resolved",
            date="2020-07-20",
            idea="stars",
            using=["four-dishes", "veritas-readout"],
            verdict="pass",
            source=ARXIV + "2007.10295",
            observed=[
                fact("stars_resolved", 2, "count", method="intensity interferometry"),
                fact("diameter_uncertainty", [0, 5], "%", method="intensity interferometry"),
            ],
            text="The collaboration measured β Canis Majoris and ε Orionis to better than 5% precision. The recorded upper bound is conservative.",
        ),
        paper(
            "ligo-install",
            "2023-11-01",
            "Two observatories add 300 m filter cavities",
            "Interferometry",
            "The Hanford and Livingston instruments each received a 300 m filter cavity as part of the upgrade.",
            "https://doi.org/10.1103/PhysRevX.13.041021",
            fact("filter_length", 300, "m", setup="full detector"),
        ),
        dict(
            type="trial",
            id="ligo-result",
            date="2023-11-01",
            idea="squeeze",
            using=["bench", "ligo-install"],
            verdict="pass",
            source="https://doi.org/10.1103/PhysRevX.13.041021",
            observed=[
                fact("noise_reduction", [4, 5.8], "dB", frequency="near 1 kHz"),
                fact("range_gain", [15, 18], "%", baseline="no squeezing"),
            ],
            text="The paper reports 4.0 and 5.8 dB reductions near 1 kHz and a range gain of 15–18%. These intervals span reported effects across instruments.",
        ),
        idea(
            "solar",
            "2024-01-31",
            "design",
            "Scale a tandem cell to a durable module",
            "Photovoltaics",
            "A tandem module reached 25% on a designated illuminated area. Cell efficiency alone cannot settle performance on a finished roof panel.",
            "Interconnection and inactive area can consume the gain of the smaller cells. Degradation could then erase the rest.",
            "Similar headline efficiencies may refer to different active areas and different devices.",
            "On one full module, measure whole-area efficiency and repeat after 1,000 hours of damp heat. Retain at least 90% of initial power.",
            source=PV2024,
            needs=[
                need("efficiency", ">=", 25.5, "%", "device", basis="whole module"),
                need("area", ">=", 1.9, "m²", "device", basis="whole module"),
                need("power_retention", ">=", 90, "%", "device", stress="1000 h damp heat"),
            ],
        ),
        paper(
            "pv24",
            "2024-01-31",
            "A 421 W tandem module",
            "Photovoltaics",
            "The 1.68 m² module delivered 25% efficiency on a designated illuminated area.",
            PV2024,
            fact("area", 1.68, "m²", basis="whole module"),
            fact("efficiency", 25, "%", basis="designated illuminated area"),
            system="glass24",
        ),
        paper(
            "flac",
            "2024-12-31",
            "Residual coding in lossless audio",
            "Audio engineering",
            "FLAC uses fixed prediction and Rice coding of residuals to preserve samples. A different signal still needs a byte count and a full round trip.",
            "https://www.rfc-editor.org/rfc/rfc9639.html",
        ),
        paper(
            "pv25",
            "2025-06-02",
            "Blade-coated tandem cells reach 27.8%",
            "Manufacturing",
            "A scalable deposition method was tested on cells. The published cell measurement cannot establish whole-module efficiency.",
            PV2025,
            fact("efficiency", 27.8, "%", basis="cell"),
            system="blade25",
        ),
        paper(
            "magic",
            "2025-06-05",
            "Stellar interferometry at MAGIC",
            "Gamma-ray astronomy",
            "An independent array reports performance and an expansion toward additional baselines. Geometry and timing calibration are specific to the instrument.",
            ARXIV + "2506.04994",
        ),
        paper(
            "pv26",
            "2026-06-18",
            "A full-area 491 W rooftop module",
            "Module engineering",
            "A shingled tandem module reports 25.6% over 1.92 m². This entry contains no result for the required damp heat exposure.",
            PV2026,
            fact("efficiency", 25.6, "%", basis="whole module"),
            fact("area", 1.92, "m²", basis="whole module"),
            system="roof491",
        ),
        idea(
            "mount",
            "2026-12-28",
            "design",
            "Mount a full panel on a light frame",
            "Mechanical design",
            "Illustrative design constraint. We have area and output measurements but no mass reading for this finished module.",
            "The frame and backing could dominate the mass even if the active layer is thin.",
            "A smaller area or a different frame might account for a lighter prototype.",
            "Weigh the same assembled module and check its full area before considering a mechanical trial.",
            needs=[
                need("area", ">=", 1.9, "m²", "device", basis="whole module"),
                need("panel_mass", "<=", 24, "kg", "device", basis="finished module"),
            ],
        ),
        idea(
            "station",
            "2026-12-28",
            "question",
            "Power a remote weather station",
            "Field instrumentation",
            "Illustrative field project. We can carry one full module. A light unit that loses output in humidity would still strand the station.",
            "Packaging trades off mass and moisture protection.",
            "Independent reports on two different panels could hide the tradeoff.",
            "Test the assembled device under a field load after weighing and environmental qualification.",
            needs=[
                need("area", ">=", 1.9, "m²", "device", basis="whole module"),
                need("panel_mass", "<=", 24000, "g", "device", basis="finished module"),
                need("power_retention", ">=", 90, "%", "device", stress="1000 h damp heat"),
            ],
        ),
        idea(
            "timing",
            "2026-12-28",
            "discovery",
            "Share a clock across a seismic array",
            "Field instrumentation",
            "Illustrative field question. Independent clocks drift apart at underground stations, obscuring differences in arrival time.",
            "Shared frequency and delay calibration could keep the channels aligned through loss of satellite reception.",
            "A common trigger may leave unequal cable delays or changing sensor response.",
            "Send the same pulse through two deployed readouts for a day. Measure worst skew under temperature changes and compare with separate clocks.",
            needs=[need("clock_skew", "<=", 100, "ns", facility="underground test line")],
        ),
    ]


def packet_case(example):
    t = example["trial"]
    frame = f"{example['site']} {example['channel']} · packet {example['index']}"
    source = "Second Wind · results/decisions.csv · " + frame + " · ordered samples"
    a, b = [row for row in t["attempts"] if row["component"]]
    scenario = idea(
        "packet",
        NOW,
        "design",
        "Fit 128 readings in 96 bytes",
        "Sensor telemetry",
        f"Every single method missed the downlink budget. The smallest used {t['best_single']} bytes for {frame}.",
        "A predictor can shrink typical values while leaving the word width unchanged. A coder can charge for only the bits it needs, but the original values may be too large.",
        "The residuals may contain spikes. A narrow coding scheme could then use even more space.",
        "Combine two reversible stages on the same 128 words. Count headers and padding. Reject any decoded sample that differs.",
        source=source,
        needs=[
            need("predictor_roundtrip", "=", 128, "words", frame=frame),
            need("coder_roundtrip", "=", 128, "words", frame=frame),
        ],
        accept=[
            need("packet_size", "<=", 96, "B", frame=frame),
            need("matching_words", "=", 128, "words", frame=frame),
        ],
    )
    singles = []
    for trace, kind, field, why in (
        (
            a,
            "predictor",
            "Signal processing",
            "Reversible prediction alone still stores every word at full width.",
        ),
        (
            b,
            "coder",
            "Data coding",
            "The untransformed distribution spends too many bits under this code.",
        ),
    ):
        singles.append(
            idea(
                "old-" + kind,
                NOW,
                "experiment",
                trace["name"] + " alone",
                field,
                f"{trace['bytes']} bytes for {frame}. The packet decoded exactly but exceeded the budget.",
                why,
                "Headers alone may be responsible.",
                "Repeat the trial and compare all 128 words.",
                source=source,
                salvage=[fact(kind + "_roundtrip", 128, "words", frame=frame)],
                needs=[need("packet_size", "<=", 96, "B", frame=frame, method=trace["name"])],
            )
        )
        singles.append(
            dict(
                type="evidence",
                id=kind + "-trace",
                date=NOW,
                title=trace["name"] + " byte count",
                field=field,
                grade="measured",
                text=f"{trace['bytes']} bytes including header. All 128 words matched.",
                source=source,
                offers=[
                    fact("packet_size", trace["bytes"], "B", frame=frame, method=trace["name"])
                ],
            )
        )
    outcome = dict(
        type="trial",
        id="packet-trial",
        date=NOW,
        idea="packet",
        using=["old-predictor", "old-coder"],
        verdict="pass" if t["fits"] else "fail",
        source=source,
        text=f"{t['method']} used {t['bytes']} bytes. All 128 decoded words matched, including any missing markers.",
        observed=[
            fact("packet_size", t["bytes"], "B", frame=frame),
            fact("matching_words", 128, "words", frame=frame),
        ],
    )
    return [scenario, *singles, outcome]


def build():
    from .activation import write

    events = past()
    examples = DATA / "examples.json"
    if examples.exists():
        events.extend(packet_case(json.loads(examples.read_text())["rescue"]))
    events.extend(write())
    from secondwind.contrasts import from_table

    events.extend(from_table((DATA.parents[1] / "examples" / "shunyi.trials.csv").read_text()))
    from .sky_examples import write as photometry_records

    events.extend(photometry_records())
    index = {}
    for item in events:
        validate(item)
        relate(item, index)
        if item["id"] in index:
            raise ValueError("Repeated id")
        index[item["id"]] = item
    (DATA / "notebook.json").write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n")
    for r in inspect(events):
        print(
            r["idea"]["id"],
            r["status"],
            r["essential"],
            [(l["id"], l["score"]) for l in r["leads"]],
        )


if __name__ == "__main__":
    build()
