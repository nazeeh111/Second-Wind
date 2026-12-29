# Check two phase discrepancies against earlier publications

The [reproduction guide](../REPRODUCE.md) identifies the inputs and intermediate files needed to repeat the analysis. Filenames in plain code refer to locally generated material.

This additional local test follows inspection of the 2018 table, existing trial outcomes and the full schedule study (`schedule.json`). Both discrepant references have already been located. Nothing in this plan establishes a blinded prediction. We will check whether the differences persist under a declared range of clock errors.

## Selection

In each of nine systems, compare the nearest scheduled transit to the printed reference center in [McDonald & Kerins (2018), Table 1](https://arxiv.org/pdf/1803.06187#page=2). Restore their stated Julian date origin. Only two have nonoverlapping nominal windows at that reference. These are HAT-P-2 b and WASP-18 b. Keep both. Use the independent, earlier tables below as numerical alternatives. The published parameters in clock-sources.csv (`clock-sources.csv`) are in days.

- [Pál et al. (2010), Table 3](https://academic.oup.com/view-large/20215996), also [page 8](https://arxiv.org/pdf/0908.1705#page=8), supply a HAT-P-2 b epoch precisely ten days earlier than the 2018 entry. Period and duration match. The 2018 study cites the Exoplanet Data Explorer. We cannot infer how its table was compiled.
- [Hellier et al. (2009), Table 1](https://orbi.uliege.be/bitstream/2268/28276/1/nature08245.pdf#page=2) give the WASP-18 b discovery parameters. [Wilkins et al. (2017), Table 2](https://www.astro.umd.edu/~hamilton/research/reprints/WilDelBar17.pdf#page=3) also list that epoch. The period matches the 2018 entry. The quoted transit durations differ. Test the full earlier set and the reference-time substitution alone, retaining both results regardless of agreement with the published mean.

## Geometry

Hold the printed 2018 row fixed as an instruction for how to fold the curve. For each older table separately assume its clock is linear. Allow epoch, period and duration to vary inside rectangular sets centered on the older values. Use zero, one and three times each reported uncertainty as the half-widths. Also include a sensitivity test with three times each error and up to ten extra minutes of common clock shift in either direction. This last tolerance is a diagnostic choice. These bounds describe sets of inputs. They have no assigned probability or joint confidence level.

Compute an outer interval containing every permitted transit at every relevant cycle. Bound the cycle numbers without selecting them from observed dips. Across the full date span of the accepted measurements, compare every outer interval touching that span with the nearest window of the fixed printed solution. A strictly positive minimum separation establishes disjointness for the entire range. An overlap of outer intervals is inconclusive. Also count samples in every nominal window and all samples which could be in any permitted window. Repeat the original screen on the full earlier numbers and on the epoch change alone for both the accepted and zero-flag samples. Do not optimize a clock on brightness residuals.

## Limitations

The objective is to identify the exact data and source choices that a replication must resolve. Neither the measurements selected by the original authors, their analysis code, nor the 2018 state of the Exoplanet Data Explorer is provided here. No formal conclusion about the analysis actually used in either paper, orbital evolution, the presence of a planet, or priority follows. All numbers refer to the stated linear models and this collection of timestamps.
