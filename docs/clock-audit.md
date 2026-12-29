# Two timing discrepancies worth checking

The [reproduction guide](../REPRODUCE.md) identifies the inputs and intermediate files needed to repeat the analysis. Filenames in plain code refer to locally generated material.

A lookup in a later observing schedule brought two older, inconsistent transit predictions to light. **The printed numbers place the observing windows at disjoint times.** The statement below concerns the numerical inputs and a specified linear clock. It does not identify which numbers the authors used in their analysis.

Read this alongside the [screening results](results.md), [schedule plan](catalog-plan.md), [source selection](clock-plan.md) and complete calculation (`clock-sources.json`). See the [reproduction guide](../REPRODUCE.md#recover-the-full-historical-comparison) for the additional data files needed to repeat these checks.

## Why the notebook reopened the question

A planet's mid-transit time is a reference date. Each orbit adds a period to that date. A scheduled transit might be thousands of periods from an archival observation. The printed time, period and window width together determine which measurements a reconstruction includes.

The [ExoClock-derived schedule from 28 December 2026](https://github.com/fran-zuch/ttv-prioritisation/blob/2c13053fb2f486f2268f1b3222816df0e764f583/output/outputs_20261228.csv) contained 7,414 observing appointments. Exactly 114 rows belonged to the [nine mapped names](../examples/targets.csv). Repeated dates for a given planet agreed on the same three numbers and scheduling flag. This permitted nine comparisons against the [published 2018 table](https://doi.org/10.1093/mnrasl/sly045). The schedule is a third-party planning product. Its [upstream transformation](https://github.com/fran-zuch/ttv-prioritisation/blob/2c13053fb2f486f2268f1b3222816df0e764f583/src/processing/catalog.py) permits fallback values. Treating its full exported dates as barycentric Julian dates is a diagnostic assumption. Review the underlying time standards before using these values in any fit.

With the changed timings, two of nine matched systems and three of 72 deliberately mismatched pairs met the screen. Under the stricter quality filter one of nine matched and four of 72 mismatched pairs passed. These counts identify sampling and false-alarm risks. The nine star files cover known systems. Each mismatch reuses one measured star and one set of timing parameters.

Two classifications changed in both quality samples.

- **WASP-33 b** moved from a review flag to a miss. On 104 accepted points the upper tail moved from 2.51% to 6.67%. Replacing only the period, from 1.21986975 to 1.21987081 days, suffices to move the tail to 6.66%. The change is 0.091584 seconds per orbit. The switch depends on a rule for this sparse dataset. It is not evidence for a physical period change.
- **HAT-P-2 b** moved from a miss to insufficient sampling. Replacing only the reference transit near the old reference date reduced the sampled transits from four to one. The nine in-window points dropped to four. This led to the check below.

The [program](../lab/clock_diagnostic.py) compared all eight combinations of original and later reference, period and duration for each star and both quality filters (`clock-diagnostic.json`). We added this diagnostic after seeing the schedule results. The six mixed inputs per comparison are hypothetical. We do not select one as the new clock. The original two complete rows and their outcomes remain visible. All dates and periods here are in days unless otherwise marked.

## Tracing the reference dates

We compared the two solutions at the crossing nearest each printed reference. For seven of nine planets the nominal windows overlap. The two exceptions prompted an independent lookup of older primary measurements. Neither choice uses brightness as an optimization criterion.

| Planet | 2018 reference date | Earlier reference date | Common period | Shift to nearest earlier-model center | Shift of schedule at earlier source date |
|---|---:|---:|---:|---:|---:|
| HAT-P-2 b | 2454397.49375 | 2454387.49375 | 5.6334729 | +30.4066992 h | +53.80 s |
| WASP-18 b | 2454644.90531 | 2454221.48163 | 0.94145299 | +5.523972 h | +18.27 s |

For HAT-P-2 b, [Pál et al., Table 3](https://academic.oup.com/view-large/20215996) and its [preprint, page 8](https://arxiv.org/pdf/0908.1705#page=8) give 54,387.49375 after subtracting 2,400,000. [McDonald & Kerins, Table 1](https://arxiv.org/pdf/1803.06187#page=2) give 4,397.49375 after subtracting 2,450,000. The restored dates differ by ten days. The period and 0.1787-day duration are identical at published precision. Adding two periods to the earlier epoch gives 2454398.7606958, still 1.2669458 days past the printed 2018 center. The nominal windows each last only 4.2888 hours.

For WASP-18 b, [Hellier et al., Table 1](https://orbi.uliege.be/bitstream/2268/28276/1/nature08245.pdf#page=2) and the discovery-epoch row in [Wilkins et al., Table 2](https://www.astro.umd.edu/~hamilton/research/reprints/WilDelBar17.pdf#page=3) specify 2454221.48163. Add 450 periods to get 2454645.1354755. The 2009 duration is 0.08932 days, while the 2018 duration is 0.09089. The 2020 solution used in a [separate check](epoch-check.md) implies a slightly different offset of 5.5217166 hours.

### Are the gaps explained by the quoted uncertainties?

For each earlier primary table, we independently varied the reported reference center, period and duration within the specified multiples of their errors. We allowed **any combination** of values inside those intervals. The numbers below are lower bounds on the separation between the edges of the nearest possible transit window and the fixed printed window. They cover every permitted transit touching the time span of the accepted archive.

| Assumed range around earlier source | HAT-P-2 b, 201 windows | WASP-18 b, 1,264 windows |
|---|---:|---:|
| Nominal | 26.1178992 h | 3.3614520 h |
| One quoted error in either direction | 25.9166184 h | 3.2033364 h |
| Three quoted errors in either direction | 25.5140568 h | 2.8871052 h |
| Three quoted errors and another ten minutes either way | **25.3473901 h** | **2.7204385 h** |

The table rounds each bound. Every unrounded gap is strictly positive. These are sensitivity checks with declared input ranges. They have no assigned joint confidence level. The 2018 row is a fixed instruction for a reconstruction and has no additional uncertainty in this calculation.

The check is geometric. At a cycle count of `n`, multiply the absolute number of elapsed orbits by the allowed period error. Add the allowed reference shift, any spare clock tolerance, and half the largest permitted transit duration. This gives a radius around the nominal center covering all possible windows. Subtract this radius and half the printed duration from the distance to the nearest printed center. If the result is positive, no window in that range can overlap any printed transit at that cycle.

To cover every cycle, the [Python implementation](../secondwind/bounds.py) uses exact fractions and a bound from the minimum period and the endpoints of the date span. A [second implementation](../tests/clocks.cjs) uses an integer grid, a wider enumeration from −10,000 to +10,000 cycles and a separate bound for the excluded cycles. Across two targets, two quality filters and four error ranges, the programs agreed on all 16 comparisons, including 11,464 window checks counted with repetitions. They also agreed on all 12 trial screens for these two objects. This tests numerical consistency. It is not an independent scientific replication.

### What the archive actually supports

| Target and inputs | Accepted samples in window | Visits | Mean dip | Outcome |
|---|---:|---:|---:|---|
| HAT-P-2 b, 2018 row | 9 / 122 | 4 | 6.29076 mmag | Miss, 5.13% |
| HAT-P-2 b, Pál et al. | 4 / 122 | 1 | 1.46356 mmag | Insufficient |
| WASP-18 b, 2018 row | 9 / 130 | 7 | −3.25629 mmag | Miss, 75.40% |
| WASP-18 b, Hellier et al. | 14 / 130 | 9 | 14.60554 mmag | Miss, 10.42% |

A millimagnitude is one thousandth of a magnitude. A positive dip means the star appeared fainter in the chosen windows. For WASP-18 b the original discovery clock recovers the reported mean dip at its published precision and selects a different set of visits. It still misses the screening threshold. A match on a rounded mean cannot establish the original reduction.

**What would resolve the issue?** Inspect the original EDE export and the exact numbers passed into the folding program. Obtain the source photometry used by the authors and their rejected observations. Confirm time frame, time standard, date origin and exposure convention. Recompute the list of in-window timestamps before comparing means or fitted periods. The public mirror supplies 130 points for WASP-18 b, while the paper reports 132. For HAT-P-2 b the mirror has 127 observations and selects 122. We cannot establish an error in the underlying analysis or a new astrophysical detection.

## Reproduction

First obtain the public observations and transcribe the source tables as described in the [reproduction guide](../REPRODUCE.md). The comparison scripts refuse to replace a differing set of saved measurements.

```sh
python3 -B -m lab.schedule_check
python3 -B -m lab.clock_diagnostic
python3 -B -m lab.clock_sources
node tests/sky.cjs
node tests/clocks.cjs
```
