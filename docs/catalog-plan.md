# Can a machine-readable schedule reopen an observation?

29 December 2026 UTC. This is a post-result extension of the [earlier screen](sky-plan.md). All previous scores and the new schedule values have been seen. The nine schedule entries have not been tested against the old photometry. The immediate aim is reliable recognition of a new opportunity, including misses. Reproducing an earlier report or making a new detection is outside this experiment.

## Fixed sample

Use the 28 December 2026 [public observing schedule](https://github.com/fran-zuch/ttv-prioritisation/blob/2c13053fb2f486f2268f1b3222816df0e764f583/output/outputs_20261228.csv) derived from ExoClock. It is a third-party scheduling product with repeated observing dates per planet. The upstream [transformation](https://github.com/fran-zuch/ttv-prioritisation/blob/2c13053fb2f486f2268f1b3222816df0e764f583/src/processing/catalog.py) prefers a barycentric mid-time and a period in days, and has fallbacks. Do not infer uncertainty or an exact time standard from the schedule export alone. See the [ExoClock IV study](https://doi.org/10.3847/1538-4365/ae3238) for the scientific context. The schedule can change independently of the paper.

Use the existing nine targets with [explicit name bindings](../examples/targets.csv). Extract only the planet name, T0, period P, duration in hours and timing variation flag. Require all repeated rows for a name to agree. Reject flags other than zero, missing fields, ambiguous identities and invalid numeric ranges. No inference of a host from a partial name. Treat T0 as a full barycentric Julian date for this diagnostic. Divide duration by 24 and round to nine places in days, keeping the source number in the receipt. The absence of a flag does not establish a constant period. Rechecking a schedule is an indication for inspection only.

Keep the same sample filters and rule. Report each matched count and every mismatched control on both accepted and zero-flag data. Count changes of decision and report the results on the printed timing as a comparison. Evaluate the schedule parameters together. Never select a mixture of clock sources that gives a more favorable recovery.

## Operational check

On a fresh local notebook with preserved measurements, read the schedule with an explicit mapping. Only an active matching target can prompt a sourced timing entry. Exercise delivery of repeated rows, a file with the same values at a later date, a changed solution and a dispute. Verify the number of computations independently of whether the result passes. The software may read a public listing and the unfiltered schedule when the user opts in. Searches and target names must remain local. Missing rows or a failed download never retract older evidence.
