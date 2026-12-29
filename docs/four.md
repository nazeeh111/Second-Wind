# When the weakest-looking method helps

During a 28-day period in the French electricity forecast archive, **every fixed blend of four neural forecasts failed** a two-part error requirement. A linear forecast called LEAR 56 missed both limits on its own. Adding it to the choices made a solution possible.

The solution used three of the neural forecasts and the new linear one. Every combination of three or fewer forecasts from this collection fails, even when the weights vary continuously. The compact [proof](../results/four-proof.json) and [independent checker](../lab/verify_four.py) use the original decimal values for verification.

![Individual methods miss at least one of two error limits. A four-method mixture meets both.](four.svg)

## What was required

Take the [five archived markets](https://github.com/jeslago/epftoolbox/tree/47d6e0629f65ebd19d3c12cb5689dbad0c2ea078/forecasts) from [Lago et al., Applied Energy, 2021](https://doi.org/10.1016/j.apenergy.2021.116983). Compare each estimate with the observed hourly price. Require mean absolute error no larger than the published LEAR ensemble in the first twelve hours of each day and separately in the last twelve, averaged over the full 28-day block. Use the archive's own clock. The grouping and pass rule belong to this experiment.

DNN denotes a deep neural network. LEAR denotes a linear autoregressive forecast with regularized feature selection. Its suffix identifies the length of its calibration window in days. The reference is a published ensemble of four LEAR forecasts. Method availability follows column order here. It is a replay of hypothetical arrivals, not a history of when these models were invented.

## Verify the first case by hand

France, 8 November to 5 December 2015. Use three parts DNN 1, one part DNN 2, three parts DNN 3 and two parts LEAR 56. Divide the sum by nine. DNN 4 receives zero. The same coefficients apply to all 672 hours.

| Mean absolute error | First half | Last half |
|---|---:|---:|
| Published LEAR reference | 4.787597 | 5.904455 |
| Four-method recipe | 4.417096 | 5.901744 |
| Remaining allowance | 0.370502 | 0.002711 |
| Average of all eight available later in the replay | 4.428150 | 5.889328 |

The earlier proof requires a share of at least about 6.85% from the entrant. This recipe uses 22.22%. The tight second limit matters. A small change in the target can close this route.

The weighted sum is enough to establish that a solution exists. To establish necessity, a separate signed inequality excludes each of the ten possible triples. The smallest of the ten certified lower bounds on excess mean error in the worse half is about 0.004947. The entire four-method library preceding LEAR 56 is also excluded. Its bound is about 0.048526. [How to read the inequalities](library.md).

## All four-member results in the forward ordering

These are the three times an arrival reopened a blocked collection and four methods were necessary. There were no larger minima among the forward reopening events. Zero-based offset counts days from the start of each market's file.

| Market and start | Offset | Choices | Integer shares in column order | Triples excluded | Recipe passes next 28 days |
|---|---:|---:|---|---:|---|
| France · 8 Nov 2015 | 308 | 5 | 3, 1, 3, 0, 2 | 10 | Yes |
| France · 22 May 2016 | 504 | 5 | 2, 1, 1, 0, 1 | 10 | No |
| PJM · 5 Sep 2017 | 252 | 6 | 2, 1, 5, 0, 0, 9 | 20 | No |

The first four columns are DNN 1 through DNN 4. The next two are LEAR 56 and LEAR 84. Divide by the sum of the integer shares. We obtained these small ratios by simplifying the optimizer's solutions and checking them again. The [display values](../secondwind/data/four.json) include every comparison, including later misses.

**Only one of the three simple recipes passed the following block.** In that block three of its individual members also passed. All three later checks are exploratory, since the archives had already been examined. This is evidence of minimum combinations in a defined historical experiment. It does not establish a forecasting advantage or prospective necessity. Allowing all eight forecasts changes the question. In fact, over 130 complete blocks, 70 needed only one method, 53 needed two and seven needed three.

## What happened across five markets

In the [paired study](partners-plan.md), the fixed rule had to select among methods that had failed across the preceding 84 days. We made 13 decisions per market, with disjoint later blocks of 28 days. Each selected weight was fixed using earlier data.

| Method | Attempts out of 65 | Passed later | Passed while both members still failed |
|---|---:|---:|---:|
| Widest interval, midpoint weight | 61 | 30 | 12 |
| Best qualifying equal pair | 57 | 25 | 9 |
| Same pair as the first row, equally weighted | 61 | 26 | 10 |
| Best earlier individual | 65 | 20 | — |
| Published DNN ensemble | 65 | 37 | — |
| Simple average of all eight | 65 | 58 | — |

The midpoint rule alone recovered four blocks missed by the equal-pair rule. The equal-pair rule alone recovered one. Five of the 12 midpoint recoveries occurred when none of the eight individuals passed. There is little evidence for a general advantage over simple combination methods. With no constraint on the number of methods, averaging all eight was a strong control. In the separate annual test the midpoint rule recovered three cases in five and the equal-pair rule recovered two. See [decisions](../results/partners-frozen.json) and [all results](../results/partners.json). The [local commitments](partners-lock.json) bind the scripts and decisions. They do not supply independent timestamps.

For the [library test](library-plan.md), we divided every market into 26 separate 28-day blocks. We started with two methods and added one at a time. A new candidate is screened only when the prior library was blocked.

| Replay | Arrivals after a failure | Earlier inequality alone ruled out the arrival | Reopened | New method alone enough | Minimum two | Minimum three | Minimum four |
|---|---:|---:|---:|---:|---:|---:|---:|
| Column order | 190 | 36 | 64 | 8 | 40 | 13 | 3 |
| Reverse | 162 | 0 | 108 | 5 | 77 | 18 | 8 |

Every exclusion agreed with a fresh search. There was no unknown verdict in the 1,820 library checks. The reverse ordering puts the four members of the reference ensemble first and produced zero early exclusions. The two orderings reuse the same blocks. These counts measure scope for saved logical tests, not end-to-end runtime savings.

The additional [minimum-size analysis](minimal-plan.md) used signed proofs to exclude smaller subsets. All 16 forward and 26 reverse transitions needing at least three methods survived the two-millionth rounding envelope. At a margin of 0.001 in each market's native price units the counts became 15 and 22. At 0.01 they fell to six and three. The [library results](../results/library.json) and [minimum-size results](../results/minima.json) include the cases. A test failing the stricter margin means robustness at that margin was not established.

## Reproduce

From a source checkout with Python 3.11 or newer, run the following compact check.

```sh
python3 -B -m lab.verify_four --download
```

This explicitly downloads two pinned public files to `.work/partners/data`. Supply `--folder PATH` instead when the two original CSVs are already available. With the digests checked, the verifier uses only rational arithmetic on the original source decimals to check the inequalities and recipes. It makes no solver calls. The final rounded values must reproduce the display exactly.

The [full guide](../REPRODUCE.md) covers the five archives, independent checks, study limitations and the on-device file monitor. No raw market tables are redistributed.
