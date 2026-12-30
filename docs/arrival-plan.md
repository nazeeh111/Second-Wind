# Can we decide before running every case?

## Question

A library of estimators failed a group-wise requirement. An additional method might change the result. How many new evaluations does an investigator have to obtain to **prove** that no fixed mixture can pass, or to **exhibit** a fixed mixture that passes for every completion? Compare the number of readings, including unsuccessful searches and methods that require all observations.

This is a replay on a finite table. Forecasting a future experiment, selecting useful papers and estimating population risk are separate problems.

## Data and ordering

Keep all earlier electricity archives available for development. The transfer test uses the [NIST JARVIS leaderboard](https://github.com/usnistgov/jarvis_leaderboard/tree/57afc55f94c8a6f4562f73a3173968cd4b2f83b1) with the exact [materials properties and models](arrival-sources.json) and [interlaboratory series](arrival-labs.json) identified separately. The tasks, file listings, lab names, article and header information were inspected before this record. Two example files and one test split were opened to check structure. The article and source index can include benchmark scores. No new mixtures or acquisition policies were scored on those inputs. Save a second local commitment to the policy before running it on these outcomes. None of these commitments has an external time seal.

For each of the six materials properties, join the six prediction files to the published test split by its identifier, with no positional fallback. Report missing, extra, invalid or duplicate IDs. Refuse ambiguous data. Use only common, finite, unique test cases. Sort common IDs by SHA-256 of the UTF-8 string `wind-evaluation/1/` followed by the ID. Take up to the first three complete blocks of 40 cases. Document exclusions. Within each block split the cases into two groups of 20 by the known test target, lowest first, breaking ties by ID. These are disjoint ranges on the test block, not physical phases.

Use the first three tabular methods in manifest order as one library. Offer each of the three remaining methods separately as the incoming method. Swap these roles and repeat for the three tabular arrivals. This tests both directions on the same observations. Never interpret the order as an invention date. Treat problem types separately and do not imply that reused methods or panels are independent.

The additional interlaboratory diagnostic uses all the published curves on the common pressure grid. In increasing lab-label order, take each curve in turn as the entrant and the preceding three in cyclic order as the old library. Split the supplied coordinate order in half, putting the extra point, if any, in the first half. Verify the reference, grid and lengths. Do not impute missing coordinates. These interpolated curves and the reference are related. The diagnostic measures saved coordinate lookups in a replay and cannot measure savings in physical experiments.

## Decision and hiding rule

Round the source decimal values to the nearest millionth, with ties to even. Require each group's sum of absolute errors to be at most 90 percent of its best old individual sum, rounded down to a whole millionth. The threshold is a research challenge, not a published success criterion. Require a single nonnegative weight vector summing to one, fixed across all rows and groups. Old libraries that already pass are reported separately.

Use two information regimes on identical rows. Count each revealed entry as one unit.

1. **Missing.** Hide every output of the incoming method. Assume no bound on a missing output. A rejection may give the incoming method enough freedom to cancel the entire residual on each hidden row. Record a positive result only when a particular recipe is guaranteed.
2. **Coarse.** Supply each output only as a bin anchored at zero. Set its group's bin width to the best old individual total absolute error divided by group size, rounded down, with a minimum width of one millionth. Bin a signed value using mathematical floor and include both endpoints. Every supplied interval contains its actual reading. This models a source that already offers coarse results. It does not measure the cost of obtaining those intervals.

Reveal up to four recommended values per round, stopping after a decision or full evaluation. The decision function gets only the current table. Use a separate routine to look up the selected IDs. Count the entire batch even if an earlier entry alone might have sufficed. Collect the complete-table answer independently. A single contradiction invalidates the certificate claim. Resource exhaustion cannot be a pass or a rejection. Count an unresolved hit as full cost and report it separately.

## Comparison

Main comparison for each information regime is total revealed entries divided by all entries across the initially blocked materials trials. Score every approach with the same batches and stopping test. Include an unoptimized order, three independently seeded permutations, largest mean absolute old error relative to the group limit, largest disagreement relative to that limit and largest shared error relative to that limit. Shared error is distance from the target to the range of old estimates on the row. Normalize by a minimum of one millionth. Include a width-first baseline in the coarse setting. Report separately by property and include the laboratory diagnostic separately. Record the number of initial decisions, passes, rejections, and early stops. If a simple policy wins, say so.

## Interpretation

Selection may learn from already visible readings. It cannot treat a prediction or a guessed value as proof. Verify every decisive certificate and test the logic on small panels by exhaustive enumeration. Treat a strategy chosen after inspecting the transfer results as exploratory. A new protocol needs fresh data to establish generalization.
