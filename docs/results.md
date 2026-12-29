# What came back to life?

**Additional study in 0.2.** [Minimum combinations in archived forecasts](four.md) reports the later tests, explicit counterexamples and independent proof checks. The [research report](../output/pdf/Second-Wind.pdf) covers the earlier studies.

The [reproduction guide](../REPRODUCE.md) identifies the inputs and intermediate files needed to repeat the analysis. Filenames in plain code refer to locally generated material.

Two unrelated archives tested different parts of Second Wind. A later orbit makes an old brightness record testable. A new pair of engineering changes makes a previously infeasible byte limit attainable. The experiments use historical data. Success here does not establish prospective discovery or general scientific judgment.

The [report](../output/pdf/Second-Wind.pdf) gives the visual summary. The [reproduction guide](../REPRODUCE.md) identifies the inputs, code, frozen decisions, model files and checks.

## 1. Can an old observation answer a later question?

The experiment uses ESA Hipparcos photometry (`photometry.csv`) and the transit times in [McDonald & Kerins (2018), Table 1](https://arxiv.org/pdf/1803.06187#page=2). The [plan](sky-plan.md) covers every host available in a pinned public mirror, nine out of eleven. The other two files were absent. The published results were already known. The archive year is represented by 31 December 1997 for replay. That is a constructed decision date.

A planetary transit makes a star slightly fainter. A later paper gives a period, a reference time and a duration. The program uses them together to identify the predicted transit windows. At least three observations across at least two separate orbits are needed. Within each transit the clipped deviations from median brightness receive one collective vote. The score is their sum divided by the square root of the number of sampled visits. Larger scores indicate a deeper or more consistent apparent dimming. The unweighted change in mean magnitude is shown independently.

How unusual is that score? Keep the data and the gaps exactly where they were. Slide the windows through one orbit, measuring the total length of offsets that score at least as high as the supplied timing. Divide by the length with sufficient coverage. The table calls this fraction the **upper tail**. The software tests every interval between adjacent changes in window membership. It holds period and duration fixed. A positive score in the top 5% prompts review. A result can pass by coincidence. The tail does not measure the probability of a planet.

| Planet | In window / accepted | Visits | Mean dip in millimagnitudes | Upper tail | Decision |
|---|---:|---:|---:|---:|---|
| WASP-18 b | 9 / 130 | 7 | −3.26 | 75.40% | Miss |
| WASP-33 b | 13 / 104 | 6 | 9.33 | 2.51% | Review |
| HD 17156 b | 3 / 138 | 1 | −0.13 | — | Insufficient coverage |
| KELT-7 b | 0 / 88 | 0 | — | — | Insufficient coverage |
| KELT-2 A b | 2 / 87 | 1 | −17.23 | — | Insufficient coverage |
| GJ 436 b | 0 / 48 | 0 | — | — | Insufficient coverage |
| HAT-P-2 b | 9 / 122 | 4 | 6.29 | 5.13% | Miss |
| HD 189733 b | 4 / 176 | 3 | 32.63 | 1.19% | Review |
| HD 209458 b | 5 / 89 | 3 | 26.36 | 1.90% | Review |

Three of nine matched solutions passed. **Four of 72 deliberately mismatched pairs also passed**, and 30 mismatches had insufficient coverage. The app refuses to use an orbit for a different star. The laboratory intentionally permutes solution labels only for this control. These 72 pairs share stars and timings, so their outcomes are correlated. The sample is small and selected for known, relatively large transits.

All three matched flags survive every interval of common timing offsets up to five minutes either side. Excluding all nonzero photometric quality flags leaves HD 189733 b with two points on a single transit. That result is then inconclusive. Two of nine matched solutions and five of 72 mismatches pass with the stricter sample. This is consistent with the need to inspect individual visits and flags highlighted by the [earlier archival study](https://arxiv.org/abs/astro-ph/0510286). See [all memberships, coverage and controls](../results/sky.json).

### Following up an actual miss

The printed WASP-18 b timing gives a mean change opposite in sign to the published dip. The [follow-up specification](epoch-check.md) holds the observations, duration and screening rule fixed. It compares three published pairs of period and reference time, including the same paper's full fit, [Patra et al. (2020)](https://doi.org/10.3847/1538-3881/ab7374) and [Deline et al. (2025), Table 3](https://arxiv.org/pdf/2505.01544#page=9). These were chosen after seeing the miss.

The later constant-period solution from Patra and colleagues has an epoch of 2458022.12523 and period 0.941452425 days. Subtracting 3,587 periods puts the nearest predicted crossing at 2454645.135381525, **5.5217166 hours** later than the printed 2454644.90531. Each window is 2.18136 hours long. The duration comes from the original table in all four conditions.

| Change relative to printed row | Readings | Visits | Mean dip | Upper tail |
|---|---:|---:|---:|---:|
| None | 9 | 7 | −3.25629 mmag | 75.40% |
| Period alone | 9 | 7 | −3.25629 mmag | 75.37% |
| Reference time alone at the nearest orbit | 14 | 9 | 14.60554 mmag | 10.66% |
| Both | 14 | 9 | 14.60554 mmag | 10.69% |

Changing the reference time alone restores the published 14.6 mmag at its reported precision. Changing the period alone leaves the dip unchanged. The two other replacement epochs also yield 14.60554 mmag at the original period. **All revised screens miss the 5% criterion.** A recovered mean and adequate evidence under this rule are different claims.

There is a further arithmetic check. At the reported old center 2448436.2359, the nearest center from the printed row is 5.1134 hours earlier. Even a change of 0.000015 days per orbit over 6,595 cycles shifts that center by at most 2.3742 hours. Both calculations assume the stated date origin and a linear orbit. The earlier paper reports 132 points and uses other fits. The NStED mirror supplies 130. Its time metadata, the paper's reduction and the exact numbers used by the authors warrant inspection. These comparisons cannot identify the cause of the discrepancy. See every tested timing and membership (`epoch.json`).

### A later schedule led back to two earlier sources

The 28 December 2026 scheduling extract (`schedule-2026-12-28.json`) changed two of nine decisions. The WASP-33 b screen lost its review flag and the HAT-P-2 b screen lost sufficient coverage. In the original quality sample two of nine correct pairings and three of 72 mispairings passed with this clock set. In the zero-flag sample the counts were one and four respectively. The schedule results (`schedule.json`) and all eight input combinations (`clock-diagnostic.json`) retain both filters.

The 2018 table and two earlier reference tables predict separate transit windows for HAT-P-2 b and WASP-18 b. Even expanding the older windows by three times the quoted input errors and an additional ten minutes of clock shift on either side left gaps of at least 25.34 and 2.72 hours over the accepted observations. This calculation assumes linear orbits, mutually comparable dates and fixed 2018 inputs. [Read the full source investigation](clock-audit.md) for the numerical argument, primary references and what a replication still needs.

## 2. Which combination deserves the next trial?

The [first plan](protocol.md) is an allocation question. For a sequence of 128 readings, which of 20 predictor–coder combinations should be tried first? The 96-byte budget is an imposed design limit. The 128 words, including missing flags, must decode exactly. The [source conversion](../inputs/README.md) defines the payload. No air quality claim follows.

After training on 4,352 packets, scoring used 2,176 packets from four other sites and a different year. Of these, 1,893 missed under all ten uncombined options. Of the stranded packets, 565 could fit under at least one pair. The other 1,328 resisted the entire tested family. Regret is mean bytes above the best actual pair, including misses.

| Selection policy | First hits / 1,893 | Mean byte regret |
|---|---:|---:|
| Signal features alone | 555 | 0.5473 |
| Signal and single-attempt traces | 550 | 0.7781 |
| Best on first 32 words | 524 | 9.9488 |
| Best fixed training recipe | 489 | 22.1220 |
| Add single-attempt changes | 96 | 10.9028 |
| Uniform expectation | 61.65 | 43.4214 |
| Check every pair | 565 | 0 |

The interaction model beat the fixed recipe and prefix, but added three wins and eight losses relative to signal alone. **The data do not establish an incremental benefit from the original failure traces.** At 64 bytes neither model recovered a packet. At 128 and 160 bytes the counts were 767 versus 776 and 230 versus 231. When time order was shuffled, both models recovered 95 of 1,904 stranded packets and the prefix method recovered 132. Signal structure matters. The application uses the simpler selector for new representation tests.

The decision rows (`decisions.csv`) include all measured single and pair sizes, predictions and choices. The [summaries](../results/metrics.json) include every channel, site and budget. Nearby stations and hours may share weather, so independent-packet significance tests would be misleading.

### What the unsuccessful trials taught us

Of 502 stranded packets with gaps, just one could be recovered by any original pair. This motivated the [representation follow-up](extension.md). A separate record of missing positions preserves continuity inside the encoder. Dividing the valid words by their exact common divisor can shrink the numerical range. Both methods restore the original words. Headers, flags, side information and padding count in full. The interventions were designed by the developer using [existing ideas](frontier.md).

In [Shunyi PM2.5, packet 15](../examples/shunyi.trials.csv), from 20 to 25 May 2016, the original minimum was 161 bytes. Positions alone used 144 and exact scale alone used 125. Adding their separate changes predicts 108. Using them together produced 92, sixteen fewer than that additive prediction and four below the target. This is one measured interaction in the chosen family. Different arms can have different best recipes.

| New search on unresolved packets | Count | Positions fit | Scale fits | Both fit | Only both fit |
|---|---:|---:|---:|---:|---:|
| Development with gaps | 501 | 33 | 102 | 214 | 79 |
| Development without gaps | 827 | 0 | 146 | 146 | 0 |
| Confirmation with gaps | 799 | 7 | 178 | 325 | 145 |
| Confirmation without gaps | 1,708 | 0 | 372 | 372 | 0 |

Five confirmation cases with gaps fit both single changes independently. The adaptive representation selector recovered 324 on its first try. Always applying both with the signal selector recovered the same 324. A fixed first-difference and Rice pair recovered 322. There is no evidence of improved selection of representations here. The [results](../results/followup.json), individual cases (`followup.csv`) and [arithmetic audit](../results/audit.json) preserve the misses.

### Choose the objective before ranking the archive

The [allocation plan](triage-plan.md) specified a different problem after development results were known. On 501 unresolved packets with gaps, a new 32-tree model learned several targets. A first repair uses a single new trial. Confirming that both changes were required means checking every pair in every arm. The same number of review slots therefore need not mean equal computation. Trying every packet is cheap here. This experiment measures selection quality under a deliberately imposed budget.

The confirmation data were held out from this model. They come from March 2015 through February 2016 at eight sites. Development used four other sites in the **later** year starting March 2016. The signal selector used the eight confirmation sites in an earlier year. This is a transfer check across data subsets, with no prospective forecasting claim.

| Priority among 799 eligible failures | First repairs in 80 | Requiring both changes in 80 |
|---|---:|---:|
| Learned repair priority | 80 | 1 |
| Learned interaction priority | 76 | 76 |
| Smallest original miss | 75 | 1 |
| Largest removable scale | 80 | 1 |
| Frozen forecast of repair | 80 | 4 |
| Frozen forecast of joint headroom | 80 | 4 |
| Uniform expectation | 32.44 | 14.52 |
| Nine neighbors, exploratory | 75 | 70 |
| Neighbors using only three features, exploratory | 71 | 69 |

The two learned lists had no overlap at 80 slots. At 40, 160 and 400 slots the interaction queue found 39, 130 and 145 cases requiring both. The repair queue found 0, 13 and 145. The difference vanishes with enough trials. Three repeated payloads reduced 799 to 796 distinct sequences without changing the main result. No development payload was repeated in confirmation. Separate site budgets totaled 83 slots and found 78 cases requiring both versus zero.

The repair queue chose only CO packets. The interaction queue chose 31 CO, 45 PM2.5 and 4 PM10. In an exploratory within-channel check the gap was 22 versus zero at 23 CO slots, 30 versus 28 at 31 PM2.5 slots and 10 versus 10 at 26 PM10 slots. Channel mix and simple geometry explain some of the separation. See the score table (`triage.csv`), [planned comparisons](../results/triage.json) and [exploratory comparisons](../results/stress.json).

### The external boundary

With native column precision in [two independent files](transfer-plan.md), none of 115 eligible embassy packets or 356 Italian packets required both interventions. **None of the 471 had a common integer divisor above one.** Removing scale could make no difference. The live interaction queue skips such inputs. Artificially adding a decimal place to whole-number streams made 8 of 122 and 2 of 361 cases require both. In the original confirmation archive, normalizing CO by its full-channel factor reduced 145 of 799 to 98 of 614. Among the same 614 indices, 135 originally needed both. Representation creates part of the opportunity. Check [the outcomes](../results/external.json), case rows (`external.csv`) and [the unit audit](../results/units-audit.json).

### Learning from earlier experiments

Does the separation survive when learning happens in calendar order? The [follow-up plan](forward-plan.md) used the year beginning March 2014 for the initial model, March 2015 for a simulated feedback round and March 2016 for the final comparison. The signal selector had learned from the year starting March 2013. The [saved selections](../results/chronological/frozen.json) commit all 20 rankings at the primary budget before scoring the new representations. Raw packets, code and weights are retained. This is a local historical test. The broader design had already used four other stations from that last weather year.

The initial model saw **414** distinct failures at four stations. There were **796** opportunities for feedback at the other eight. In the final year at those eight stations, 1,047 of 4,352 packets contained gaps. Exclude 102 payloads already examined at the other sites and 21 additional repeats. Of 924 remaining, 26 already fit an old recipe. All **898** others missed under every old method. A first repair worked on 381, at least one joint recipe worked on 383, and 157 could fit only with both changes. The two individual changes each worked somewhere, on 23 and 207 inputs respectively.

| Initial priority | First repairs in 90 | Needed both in 90 |
|---|---:|---:|
| Learned repair priority | 90 | 29 |
| Learned interaction priority | 85 | 80 |
| Nine neighbors, 34 features | 85 | 77 |
| Nine neighbors, old minimum, gaps and divisor | 85 | 81 |
| Smallest original miss | 75 | 0 |
| Largest exact divisor | 90 | 0 |
| Predicted joint headroom | 90 | 1 |
| Uniform expectation | 38.18 | 15.73 |

The two learned lists shared 29 entries. **Changing the objective worked. The forest failed to beat the simplest neighbor model.** Interaction priority also found more joint-only cases than repair priority in each of eight separately budgeted stations. In the pooled 45, 180 and 449 slots the two methods found 42 versus 12, 139 versus 65 and 157 versus 157. A larger budget removes the advantage.

The next comparison varied how a model uses **80 earlier trials**. Each choice rule selected among the same 796 failures without their outcomes. The model then learned from its own chosen results and the original 414. It ranked the final year for cases needing both interventions. The last row uses a larger feedback budget.

| How earlier trials were selected | Needed both in the feedback set | Later first repairs in 90 | Later cases needing both in 90 |
|---|---:|---:|---:|
| No update | — | 85 | 80 |
| Likely repair | 13 | 83 | 81 |
| Likely interaction | 61 | 90 | 89 |
| Uncertain interaction | 62 | 86 | 85 |
| Uncertain cause given a fit | 34 | 86 | 83 |
| Eight uniform draws, mean | 16.25 | 85.75 | 83.75 |
| All 796 outcomes | 145 | 88 | 86 |

The eight uniform updates found 84, 84, 84, 83, 85, 83, 83 and 84 joint-only cases in 90, by seeds 100 to 107. The conditional uncertainty proposal did worse than this mean and both the interaction and ordinary uncertainty policies. **It failed its stated comparison.** The highest observed count came from selecting likely interactions. At 180 slots that same choice found 138, one fewer than leaving the original model alone. At 449 both found all 157. Adding every label was no guarantee of a better shortlist. Selection across multiple policies on a single archive cannot establish which policy will win on new data.

Training selections (`feedback.csv`), [feedback outcomes](../results/chronological/learning.json), frozen scores (`scores.csv`), measurements (`measured.csv`) and [all planned comparisons](../results/chronological/outcomes.json) make it possible to trace the result to individual cases.

#### Two checks added after seeing the result

1. **How much did the training examples explain?** We supplied the same earlier cases to the nine-neighbor model using the three simple features. With likely-interaction feedback its count moved from 81 to **86**, compared with **89** for the forest. Twenty places fell among 26 tied entries. Even the best selection among those ties would give 87 under the same neighbor definition. Letting the neighbor model choose its own 80 examples yielded 63 earlier joint-only cases and 85 later ones. At 180 later slots, both methods given the same interaction feedback found 138. With uncertainty-based feedback at 180 the neighbor model found 142 versus 133 for the forest. See the case scores (`neighbor-scores.csv`) and [ordering and tie checks](../results/chronological/neighbor-control.json).
2. **What if the repair ranking also sees the new labels?** Using the very same weights after learning from the 80 likely interactions, the repair output selected 89 first repairs and **22** joint-only cases in 90 slots. The interaction output selected 90 first repairs and **89** joint-only cases. The updated repair ranking was computed after opening the outcomes. The app compares these two outputs when the user selects that feedback. See the additional forecasts (`repair-scores.csv`) and [control results](../results/chronological/repair-control.json).

The controlled byte tests establish necessity within the tested family. This case structure makes it possible to learn what to inspect even when affordable review is scarce. The results do not measure researcher time, field performance or a causal effect of a model on a laboratory. Repeated instruments and weather link nearby samples. A prospective test across laboratories remains open.

## 3. Can a previous connection help find another paper?

The first [retrieval test](retrieval-plan.md) asked whether merging mechanism and literal similarity improved the first five results for 139 method-inspiration queries in a 284-paper pool. Mean recall was 56.07% for direct similarity, 55.20% for BM25 and 43.17% for the pooled score. The display cutoff reduced visible recall further. This is why the app keeps cross-field hypotheses separately. Details appear in the [retrieval output](../results/retrieval.json) and [model cards](models.md).

### When an old endorsement harms a new search

In an [exploratory replay](experience-plan.md) of the same benchmark, 108 labeled development links simulated useful votes. On 139 test problems, allowing these votes to reorder direct results changed the first five on 137 problems. Four gained a labeled paper and 17 lost one. Mean recall fell from 56.07% to 48.49%. After removing the 22 candidate papers seen in development, recall fell from 58.95% to 52.78% among 127 remaining queries. Reversing the votes restored the original outputs on every query in both pools.

In the first condition, 199 extra learned suggestions recovered seven labeled links. The next 199 direct results on the same queries recovered ten. Including the mechanism suggestions produced eight hits in 340 additional slots, compared with 17 for the same number of further direct results. Sixteen extra suggestions had zero overlapping indexed terms, one of which hit a labeled paper. None of five such suggestions hit a label after excluding seen papers. The corpus is mainly NLP and cannot demonstrate transfer between scientific disciplines.

These [negative results](../results/experience.json) changed the product. Votes from a different project can produce a separately labeled suggestion. They no longer move the direct ranking. Results for the originally tested behavior remain reproducible with `lab.experience`. The revised behavior can be checked with `lab.release_retrieval` on the same data as a regression test.

On the [production regression](../results/release-retrieval.json) the first eleven direct results were identical with and without the other projects' reviews on all 139 queries. This also held for the 127-query restriction. Direct recall in five returned to 56.07% and 58.95% respectively. After the first five, 206 learned suggestions yielded seven hits versus nine using the next direct results. With both extra lists, 322 suggestions yielded eight hits versus eleven further direct hits. These comparisons support keeping the extra lists optional. They provide no evidence that a user with a fixed reading budget should prefer suggestions over reading further down the direct list.

The project still needs [a prospective comparison](frontier.md) with real laboratory decisions, unseen developments, independent checks and matched researcher time.
