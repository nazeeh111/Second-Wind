# How to test your own estimates

Suppose two instruments estimate the same displacement. One misses the lab tolerance in the cold. The other misses it after warming up. You have retained the actual readings and the two sets of estimates. Would a fixed blend satisfy both requirements? If every blend fails, what would a third instrument have to contribute?

Second Wind evaluates numerical estimates for the same quantity on the same cases. It never blends physical devices or instructions. A researcher decides whether it makes sense to combine the outputs. Keep the same units, observation IDs, target definition and method versions. If your scientific question needs causal identification, this test alone cannot answer it.

## Try a whole project offline

From the root of the source tree, use Python 3.11 or newer.

```sh
python3 -B -m lab.demo_partners
python3 -B -m secondwind --db .work/sensor-demo/notebook.sqlite3 since 3
```

The example is constructed. Three methods fail. A fourth estimate fails on every group by itself and allows a four-method blend. The first three receive one fifth each. The fourth receives two fifths. The proof from the old library requires the newcomer to supply at least 17/50 of the mixture. This is a necessary condition. It does not promise that every larger share passes.

Open the generated history in the editable app with `python3 -B -m secondwind --db .work/sensor-demo/notebook.sqlite3 serve --port 0`. Open **My research** and inspect the fixed mixture project. Revision 3 contains the failure. Revision 5 contains the successful check. If you edit that demo notebook, choose a fresh directory with `--out` for your next demo.

## Prepare a table

Save plain UTF-8 text as `calibration.partners.csv`. Here is a smaller example from an imaginary test.

```csv
id,group,observed,budget,Optical,Thermal
A1,Cold,10,0.6,11,10
A2,Warm,10,0.6,10,11
```

- **id** names an observation and must be unique. Use a new ID for a distinct measurement.
- **group** labels a condition that needs a separate pass. Use the same group name for related observations.
- **observed** is the independently measured outcome.
- **budget** is a nonnegative contribution to the group's absolute error allowance. The group passes when its mean absolute error is no larger than the mean budget in that group. Each row has the same influence. This is not an individual limit on each row.
- To compare with a baseline, replace the fourth column name with **reference** and put its prediction in each row. The allowance in each group then equals that reference's mean absolute error.
- The remaining columns are methods in arrival order, each with one estimate on every observation. A method that misses any group fails.

Use 2–16 methods, 1–24 groups and up to 20,000 observations. The byte limit is 8 MB. Use ordinary signed decimals with at most twelve digits before the decimal point and six after it. No empty cells, exponent notation, quotes, embedded commas or formulas. Start names and IDs with an ASCII letter or digit. Use at most 80 characters. The remaining characters can also include spaces and `._:+/-`.

## Explore the range

Choose **Estimates → Use my estimates** in the editable app or offline reader. Load the worked example or paste your rows. The two methods in this example need an optical share of 40–60%. The reader selects 50%, the midpoint. The table lists all pairs of failed methods, their ranges or the groups that rule them out. A range of zero width can still contain a solution.

The editable version also finds the smallest number of methods in any passing fixed mixture, including a single method when it suffices. Both searches break ties in the original column order. The pair search favors the widest tolerable range. The minimum search returns the first feasible set of that size, which may be different. The viewer limits large interactive pair searches to two million row and ordered-pair combinations. For a large table, use the command line.

A later table must use different observation IDs and the same groups, units, target definition and selected method names. Avoid overlap in the underlying observations even if IDs differ. Confirm chronology yourself. The software can detect repeated IDs but cannot establish independence, rule out upstream leakage or detect a change of units from a column of numbers. A later pass does not prove the same methods are still necessary.

## Remember the failure

Choose **My research** and **Record earlier test**. Alternatively put the first version of your table into the notebook inbox, with a plain name ending in `.partners.csv`. The local watcher runs while the app or `watch` command is open. To check a folder just once use the following command.

```sh
python3 -B -m secondwind --db .state/my-lab.sqlite3 scan --inbox .state/estimates
```

Append one or more columns to the same table without editing previous rows, labels, predictions or target cells. Save it to the same filename, preferably by moving a completed file into place. On the next scan, a verified earlier rejection can rule out the entire expanded library with no new search. If that test cannot exclude the new result, Second Wind checks all mixtures again. A repeated file adds nothing. A changed observation or target creates a separate project. Changed earlier method data cannot reuse the old proof. You can challenge or withdraw earlier evidence in the journal.

The journal stores names, input fingerprints, results and arithmetic proofs. Keep the underlying CSVs yourself. The proof contains derived information and may be sensitive. Preserve it privately. Archiving an earlier test does not save a later table.

## Save and replay a proof without a notebook

```sh
python3 -B -m secondwind partners .work/sensor-demo/before/calibration.partners.csv --save .work/before.json
python3 -B -m secondwind partners .work/sensor-demo/arrival/calibration.partners.csv --prior .work/before.json --later .work/sensor-demo/later/calibration.partners.csv
```

The first command refuses to overwrite a file. Supplying a receipt for the same columns checks the saved proof. Supplying additional columns checks whether the proof still applies. The receipt records exact integers as text so browser export preserves large numbers. The reader verifies all bound calculations before reuse. The checks detect changing inputs and invalid proofs. They cannot authenticate whoever issued the observations.

The result `blocked` excludes every fixed convex combination of these named methods under these limits. The result `feasible` comes with a verified mixture and the smallest number of methods required. Positive `margins` are unused mean error allowances. The result `undecided` means a search limit was reached. A search may try at most 384 subsets, 128 rounds per subset and 10,000 pivots per game. Table validation, arithmetic or resource errors are reported separately. An inconclusive search cannot produce a failure receipt.

See [how the proof works](library.md), the [archived findings](four.md) and the [reproduction instructions](../REPRODUCE.md).
