# Locked comparison for the first retry

28 December 2026. Written before implementing the codecs or measuring any packet sizes. This is a local analysis plan for historical data, with no external registration. Headers, example rows, counts and some column ranges have been inspected. The size outcomes remain to be computed.

## Question

Can measurements left by failed individual attempts help choose which combination of two techniques to retry first? A researcher facing a byte limit may have more combinations than validation slots. A useful learning system should improve the first test over reusing one historically good recipe. A cheap partial trial might already suffice. Compression is an instrument for testing that question. The trial does not establish the novelty of a codec.

## Cases and boundary

Use Song Chen's [Beijing Multi-Site Air Quality](https://doi.org/10.24432/C5RK5G) historical hourly observations. Order the 12 station file names lexicographically. Train on the first eight stations, March 2013 through February 2014. Reserve the final four stations, March 2016 through February 2017, for one primary evaluation. Use consecutive disjoint packets of 128 readings per column starting at the first hour of each period. Omit only the trailing incomplete packet per series. Keep repeated and missing values including constant signals. Count each packet once within a budget.

Represent TEMP, DEWP, PRES, RAIN, WSPM, PM2.5 and PM10 in tenths, CO in whole units, rounding half away from zero. Use signed 16-bit words with −32768 reserved for a missing reading. This conversion defines the device payload. Losslessness concerns the payload only, including the missing markers. The CSV, time grid and station metadata are outside the packet. Store source digests and count conversions. Do not evaluate air quality, infer health effects or use individual-level data.

## Intervention

For the exact same 128 words, try doing nothing, each transform alone (previous sample, linear prediction, lag 24, previous-word XOR, constant offset), each coder alone (DEFLATE, bit planes with DEFLATE, local bit widths, Rice codes), then every transform with every coder. Count header and padding. Check exact reconstruction in each cell. Stop on any mismatch. The original samples and individual traces are available to the selector. No joint result for that packet is available to it before the choice. A proposed repair earns credit only on a checked full-size trial.

A block is stranded when **every** individual method misses 96 bytes including header. The main endpoint is the fraction of all stranded blocks recovered on the first full joint trial. Also report the number no pair can recover, the rate among recoverable blocks, failed first trials, regret in bytes relative to exhaustive search, site ranges, and results at 64, 128 and 160 bytes. A smaller packet is better. An exact fit passes. No significant-digit or threshold adjustment after inspection.

The candidate model learns the departure of a pair's size from what separate changes in size predict. Fit shared regression trees on single-attempt traces and cheap signal descriptors from the training split. Use no station, date, channel or downstream outcome as a feature. Rank by predicted size. Freeze before the test. Contrast an otherwise similar signal-only model, the fixed pair recovering the most stranded training blocks per budget (break ties on mean size), the pair winning on the first 32 samples with its own header, simple addition of individual changes, uniform random choice in expectation and the full-search ceiling. Include a shuffled-time control on the test data to disrupt serial predictability while preserving each histogram. One joint trial is the accounting unit for first-try success. A prefix trial has additional compute cost. This is a decision study, not a speed comparison.

## Interpretation

A useful intervention must beat the best fixed training recipe and the cheap prefix rule on the primary held-out rate to support a claim of better first choices. A tie or loss restricts conclusions. Evidence for incremental use of failures also requires improvement over signal-only. Report every comparator regardless. Correlated packets, overlapping meteorology and four sites make independent packet confidence intervals inappropriate. Show site-specific paired differences and avoid population significance claims. Structural interaction, predictive usefulness, achieving a threshold and historic impossibility are separate questions.

The most direct rival is one good static transform. Others are prefix compressibility, a favorable threshold, a missing-value artifact and the selection of homogeneous channels. Show both complete and missing subsets, channels and all budgets. The strongest next test would be a prospective blinded archive with costly measurements. No such replication is assumed here.
