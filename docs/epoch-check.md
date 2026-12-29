# Why did the WASP-18 b screen fail?

29 December 2026 UTC. This is a follow-up to a miss in the archive screen. I have already seen all nine screen results, the four decoy flags, the published parameters below and an approximately 5.5 hour offset between quoted solutions. The following comparisons were specified before scoring the revised timings on this light curve. No calibration, timescale or data releases will be adjusted to fit a result.

The row for WASP-18 b in [McDonald & Kerins (2018), Table 1](https://arxiv.org/pdf/1803.06187#page=2) gives epoch 2454644.90531 after restoring the stated origin, period 0.94145299 d and duration 0.09089 d. The paper reports a positive depth, with 132 samples in its series. Our public NStED export has 130, and our box screen returned a negative difference on nine selected points. Versions, accepted samples, time conventions and estimation procedures can differ. There is insufficient information here to determine what numerical input went into their analysis.

## Fixed checks

Use three published timing pairs with the original duration held fixed. The first line below is a consistency check and incorporates the old data. Treat the others as literature sensitivity checks. None is an independent discovery test.

| Source | Transit center (days) | Period (days) |
|---|---:|---:|
| [McDonald & Kerins, two-parameter full fit](https://arxiv.org/pdf/1803.06187#page=3) | 2457319.80197 | 0.94145267 |
| [Patra et al. (2020), constant period](https://doi.org/10.3847/1538-3881/ab7374) | 2458022.12523 | 0.941452425 |
| [Deline et al. (2025), Table 3](https://arxiv.org/pdf/2505.01544#page=9) | 2458375.169847 | 0.941452379 |

For each pair, evaluate the predicted center nearest the originally quoted epoch by adding an integer number of periods. Report its offset and compare to a full transit duration. Check the same arithmetic back at the published Hipparcos center 2448436.2359 d. Compare the offset to the maximum shift across the period search of ±0.000015 d in the original account. This tests numerical consistency under a constant period. It cannot identify the origin of a discrepancy.

On the same 130 accepted readings and again with quality flag zero, apply four changes per solution. Keep the original numbers, replace just the period, replace just the center at the matched orbit number, and replace both. Keep both input membership and phase-tail results. Never adjust either number using a Hipparcos residual. Retain misses and control results. The primary nine-star screen stays frozen. To accommodate all reported period digits, extend the integer tick resolution from eight to nine decimal days and require byte-identical replication of the full earlier screen first. The published date conventions are treated as numerically comparable for this coarse diagnostic. No inference on orbital decay or a scientific correction follows from it.
