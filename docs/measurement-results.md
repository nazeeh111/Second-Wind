# What became possible before the last reading?

On eight selected 40-case comparisons, two specific readings unlocked a fixed recipe. No choice of a single reading could have established that result, even with the most helpful value in its allowed range. Those eight findings survived a check on the original decimal strings. **Four of the eight frozen recipes passed on the other material IDs. In each of those four, the new method passed alone too.** These experiments establish a way to decide what to check, with a clear reason to test transfer separately.

[Try a real case](#replay-the-band-gap-result) · [Method and proof](decision-map.md) · [Reader instructions](measure.md) · [Reproduce](../REPRODUCE.md)

## Replay the band gap result

```sh
python3 -B -m lab.relive --download
```

Open `.work/arrival/replay-2/Open replay.html` locally. The first run needs seven public ZIP files. The program checks each file against its pinned Git blob and reuses local copies. No private measurements are sent. Choose `--case 1` through `--case 8` to explore other rows in the table below. The last six require the earlier tasks for ID exclusion. The generated page and its neighboring files contain source measurements and stay outside the release.

The example starts after 32 of 40 ALIGNN estimates have been revealed to full evaluation precision. Three earlier methods, CFID, a random forest and XGBoost, failed the group limits even when allowed to blend. The new method has a coarse estimate on every other row.

1. **Check the minimum cost.** Eight singleton choices and 28 pairs remain. Even a perfect result on any one of those rows would leave the decision open.
2. **Map this pair.** The blue polygon shows where two readings would suffice, whatever the other six values turn out to be. The two IDs are JVASP-70618 and JVASP-41044. This is a retrospective illustration chosen after evaluating the comparisons.
3. **Reveal the two values.** The first leaves the result open. Taking the second by itself also leaves it open. Together they admit one fixed combination of XGBoost and ALIGNN. Its exact shares are 132221/1060051 and 927830/1060051. A simpler one-third and two-thirds recipe also fits.
4. **Check other materials.** Keep those original exact shares. On the other 1,775 IDs the lower band misses its limit. The upper band passes. The new cases do not support using this recipe as a general solution.

Every example includes a machine-checkable proof of the minimum, a joint map and the before and after tables. The replay itself has access to the archived answers so it can reveal them. The evaluation routines receive only the current masked panel when choosing a request. Inspect the [adaptive study](../lab/early_study.py), [design evaluation](../lab/design_study.py) and [precision check](../lab/precision.py).

## What was measured

We replayed archived outputs from the [NIST JARVIS leaderboard](https://www.nist.gov/publications/jarvis-leaderboard-large-scale-benchmark-materials-design-methods) at [one pinned revision](https://github.com/usnistgov/jarvis_leaderboard/tree/57afc55f94c8a6f4562f73a3173968cd4b2f83b1). A **reading** is a lookup of an incoming method's published output on a known case. A **panel** is a set of cases with fixed earlier predictions, one incoming method and an error rule. Neither measured time nor physical testing costs are available.

The first experiment used six properties and two groups per block. For each group the required total error was 90% of the best earlier individual total, rounded down to a millionth. The follow-up excluded all 544 earlier IDs and used four other properties. It required matching or beating a designated published competitor on one group. That competitor was unavailable as an ingredient. Of 512 panels, 369 already passed using earlier methods and were excluded from acquisition comparisons.

In the **missing** condition all incoming outputs start unknown. In the **coarse** condition each starts in a bin one earlier error scale wide. Bins are supplied for free in this simulation. New values arrive in batches of up to four. All policies use identical stopping rules. Three seeded orders, original order, earlier error, disagreement, shared error and width were included as controls.

| Materials study | Available lookups | Adaptive | File order | Fewest among simple orders | Stopped early | Reopened early |
|---|---:|---:|---:|---:|---:|---:|
| Six properties, missing | 4,080 | 2,184 | 3,668 | 2,616 by error | 88 / 102 | 0 / 12 |
| Six properties, coarse | 4,080 | 860 | 1,100 | 1,008 by width | 100 / 102 | 11 / 12 |
| Four other properties, missing | 5,720 | 3,728 | 5,076 | 3,716 by error | 88 / 143 | 0 / 54 |
| Four other properties, coarse | 5,720 | 2,348 | 2,512 | 2,348 by error | 126 / 143 | 37 / 54 |

On the first study adaptive ordering saved 432 lookups against the strongest simple order with unknown values and 148 with coarse information. The second study **lost by 12** on missing values and **tied** on coarse values. Width was the preselected coarse comparator on the follow-up and used 2,512 lookups. With one group the supplied widths tie, so that comparator falls back to file order. The table above also reports the best simple order retrospectively.

Most of the gains were early rejections. With entirely unknown entries, no recipe using the incoming method gets a uniform guarantee until the last unknown is bounded. Among coarse panels, 57 in the first study and 54 eligible panels in the second settled without an exact lookup. No reported decision disagreed with a complete-table check. All attempted searches in these comparisons returned a result.

| Property | Eligible panels | Missing, adaptive / error | Coarse, adaptive / width |
|---|---:|---:|---:|
| Bulk modulus | 18 | 460 / 496 | 252 / 288 |
| Exfoliation energy | 12 | 288 / 328 | 100 / 128 |
| MBJ band gap | 18 | 348 / 432 | 132 / 128 |
| Shear modulus | 18 | 360 / 452 | 108 / 196 |
| SLME | 18 | 332 / 404 | 92 / 116 |
| Spillage | 18 | 396 / 504 | 176 / 152 |
| Dielectric response | 20 | 664 / 672 | 512 / 520 |
| Formation energy per atom | 62 | 2,028 / 2,000 | 1,500 / 1,588 |
| Magnetic moment | 30 | 528 / 552 | 180 / 232 |
| OptB88vdW band gap | 31 | 508 / 492 | 156 / 172 |

One shear-modulus submission, `kgcnn_dimenetPP`, has 1,966 of 1,968 predictions within 0.000002. This is a reason to inspect the source. It does not establish a preprocessing error. Dropping **the entire shear property** after inspecting it leaves 1,824 versus 2,164 lookups with missing estimates and 752 versus 812 with coarse estimates. The two adaptive wins survive that sensitivity check. Width still wins on MBJ band gap and spillage.

The separate [CO₂ reference study](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=924315) reports eleven participating laboratories. We used twelve [archived curve entries](https://pages.nist.gov/jarvis_leaderboard/EXP/Spectra/nist_isodb_co2_RM_8852/) of 119 coordinates each. Five earlier libraries already passed. On seven eligible comparisons the adaptive order used 644 of 833 lookups against 652 for shared error when missing. With coarse bounds it tied file order at 64. The reference and curves are related, and coordinate lookups are not independent experiments.

[Original plan](arrival-plan.md) · [Input versions](arrival-sources.json) · [Curve versions](arrival-labs.json) · [Locked files](arrival-lock.json) · [All controls](../results/arrival.json) · [Follow-up plan](transfer-screen-plan.md) · [Follow-up inputs](transfer-sources.json) · [All follow-up controls](../results/transfer-screen.json)

## Two different tests for joint evidence

**The first pair in the original order.** Of the initially open coarse panels, we checked 45 in the first materials study, 89 in the follow-up and two in the curve diagnostic. Take the original first two suggested readings. In four of 136 comparisons their actual values jointly ruled out a blend while either alone left it open. All four involved the same incoming model, `kgcnn_dimenetPP`. None of these first pairs could guarantee a pass by themselves. The two geometry implementations agreed on all 136 maps. [Plan](region-plan.md) · [Results](../results/regions.json)

**Search every single reading and pair at each decision point.** We then used all 215 and 587 pre-batch states of the two materials studies in the coarse regime. They comprise 104,194 and 243,032 choices of one or two readings. These are repeated states within panels. The price can be established by reusing signed tests and feasible blends. The search used 522 and 1,405 additional feasibility solves, counting one ranking projection per state and excluding initial decisions, checks and later scoring. The comparison is a count of choices and solver calls, not a wall-clock speedup.

| Study and requested outcome | One reading could suffice | Two were necessary and could suffice | Neither could suffice | Selected pair delivered that outcome |
|---|---:|---:|---:|---:|
| First, reopen | 5 | 6 | 204 | 2 / 6 |
| First, reject | 20 | 29 | 166 | 1 / 29 |
| Follow-up, reopen | 15 | 24 | 548 | 6 / 24 |
| Follow-up, reject | 36 | 38 | 513 | 3 / 38 |

There were no incomplete price conclusions in this replay. The right column is important. A possible decisive outcome can be unusual. For instance, on 35 of 38 follow-up stages the first minimum pair priced for rejection left the comparison open at its actual readings. The program can exclude an inadequate budget even when it cannot predict what the instruments will say.

At the first stage, no one- or two-reading request could establish a pass on any of the 134 initially open materials comparisons. Five first-study and six follow-up stages admitted rejection only through a pair. The first minimum rejection pairs delivered zero and two actual rejections, respectively. The two positive-study counts above arise later. [Exploratory plan](design-plan.md) · [Recorded costs](../results/designs.json)

## A harder check on every positive pair

Reconstruct the eight stages at which the first minimum pair for reopening actually worked. Keep exactly those cases and choices. Evaluate the full decimal source predictions and targets, expand each still-hidden interval by half a millionth at both ends, and compute the group limits without rounding. Check the old library, all individual options, the fixed rounded-study recipe on those wider intervals and the same recipe on all complete source values.

Each original recipe still passed on its own panel. Every individual option was still excluded as a way to guarantee a pass at that stage. The two selected readings therefore had genuine joint decision value under these assumptions. Two of the resulting recipes used the incoming method alone. **Needing two readings and needing two methods are different claims.**

| Replay | Property | Earlier exact readings | Other IDs | Frozen recipe | Incoming alone |
|---|---|---:|---:|---|---|
| 1 | Bulk modulus | 28 | 1,928 | Miss | Miss |
| 2 | MBJ band gap | 32 | 1,775 | Miss | Miss |
| 3 | Formation energy | 36 | 5,532 | Pass | Pass |
| 4 | Formation energy | 36 | 5,532 | Pass | Pass |
| 5 | Formation energy | 20 | 5,532 | Pass | Pass |
| 6 | Magnetic moment | 20 | 5,182 | Miss | Miss |
| 7 | Dielectric response | 16 | 4,409 | Pass | Pass |
| 8 | OptB88vdW band gap | 36 | 5,532 | Miss | Miss |

Equal weights across the four methods passed only on replay 7, where all individual methods also passed. A search over small integer recipes up to total weight 32 found seven alternatives on the original panels. They led to the same seven transfer verdicts as the original recipes. No such small recipe was found for replay 8. The interactive file uses six-place inputs and produces the same eight transfer verdicts. [Precision plan](precision-plan.md) · [Exact output, margins and controls](../results/precision.json)

The other IDs are disjoint from their own fit block, but some were used elsewhere in these studies. Methods, tasks and comparison groups recur. The cases were selected for local success. These rates cannot estimate success on future discoveries. The material IDs index computed properties. The exercise does not demonstrate a new material, savings in laboratory time, or a benefit over a single strong method on independent laboratories.

## What a reproduction can establish

The plans and code were pinned locally before the corresponding runs. The extension studies followed inspection of earlier outcomes. These commitments have no independent timestamp. Source hashes check file identity. The two implementations check decisions, ranges, selected queries, costs and proof arithmetic. They share a mathematical specification and can share conceptual errors.

The [reproduction guide](../REPRODUCE.md) includes exhaustive tiny cases, independent arithmetic rechecks and signed boundary checks. A useful next scientific test would fix real per-case prices and acceptance criteria before a collaborator collects new data, measure the cost of providing the initial ranges and then compare the frozen recipe to individual alternatives on another instrument.
