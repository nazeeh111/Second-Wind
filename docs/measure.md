# Choose a measurement before running it

A camera gave 54 on a warm target of 50 and 8 on a cold target of 10. The acceptable error is one unit in each condition. You have a new laser, a rough range on each target and time for one precise reading. **Which result would make a second reading unnecessary?**

Open [Start.html](../Start.html) from the extracted project folder. A current browser is enough. The same workspace appears under **Next measurement** in the live notebook and the compiled reader.

![Which laser readings would bring both targets within tolerance?](decision.svg)

## Try the example

1. Choose **48**. A half camera, half laser recipe gives 51 on the warm case. On the cold case, the laser could still be anywhere from 11 to 13. The blend will be between 9.5 and 10.5. The cold reading costs three times as much as the warm one and can be skipped for this decision.
2. Choose **50**. The second reading now matters. Select **Map two readings**. Put 50 and 12 in the two fields. The reader gives a working recipe. Change 12 to 12.000001 and the recipe becomes impossible. The map explains the constraint they violate.
3. Go back and choose **53**. Camera and Laser would both be too high on the warm target. This alone rules out the entire family.
4. Choose **48** again and press **Apply**. Select **Check on new cases** and use the example follow-up. The frozen blend misses and Laser alone works. A proof on the first table can be correct even when the recipe fails on a different table.

The example is constructed. For a real experiment with eight readings still unknown to full precision, run `python3 -B -m lab.relive --download` from the project root. This downloads seven pinned public archives, checks their identities and generates a local document. Open `.work/arrival/replay-2/Open replay.html`. [See the source and results](measurement-results.md). Keep the replay files local. They contain the original data.

## Use a spreadsheet

Select **Use my data** and paste a range of cells with the header row, or drop a CSV or TSV file. Review the proposed column assignments. Rename or ignore columns as needed in the source table. The current session only changes when you submit the review.

```csv
id,group,observed,budget,cost,Camera,Laser
A7,Warm,50,1,1,54,25..55
B2,Cold,10,1,3,8,11..13
```

| Role | What belongs here |
|---|---|
| Case ID | Unique, stable label per observation. The importer can number a sheet if you explicitly choose it. Preserve those numbers in every reply. |
| Group | Optional operating condition, instrument or evaluation stratum. Without it all rows are one group. |
| Observed | The known value the methods are estimating. Keep these out of blind measurement requests. |
| Error limit | Each group passes if its **mean absolute error** is at most the group's mean limit. Give each case its own group if you need a hard limit on every case. You can supply one constant limit in the importer. |
| Reference prediction | Alternative to the error limit. Match or beat this method's mean absolute error in every group. It cannot participate in the blend. |
| Reading cost | Optional whole number from 1 through 1,000,000 in a common unit, default 1. Costs add. |
| Earlier methods | One through eleven complete columns. Include only estimates on the same cases and in the same units. |
| New method | A number, an inclusive range such as `-2..4`, or `?` for a completely unknown output. A blank, `NA` or `N/A` also means unknown. You can add an empty method by naming it during import. |

For the command line, keep the input field names in the example, use exactly one of `budget` or `reference`, and put the incoming estimate last among method columns. Only use names beginning with a letter or digit and short plain labels. The reader accepts comma, tab or semicolon delimiters and ordinary decimal numbers with up to six fractional digits. It never rounds a spreadsheet on your behalf. Use one line per case. Limits are 20,000 cases, 24 groups and 8 MB per file.

**Check the assumptions.** Each estimate is a scalar. All weights are nonnegative, sum to one, and stay the same across every case and group. One method alone is allowed. The observed column is treated as fixed. An interval must cover every value you wish to protect against. The model allows all combinations of endpoint errors. Correlated errors can make this conservative. Treat statistical confidence intervals as assumptions if you choose to use them.

Duplicate predictions, predictions equal to the observations and nearly constant outputs can be misleading. With at least 20 exact values the reader checks identical columns on complete data. It also trims one percent per tail, rounded down to whole rows, and flags a remaining span at most one ten-thousandth of the observed span on those cases. These notices do not alter the proof.

## Read the answer

- **Already passes.** An earlier recipe works. The new method is unnecessary for this question.
- **Reopened.** A particular fixed recipe works for every remaining value allowed by the table.
- **Ruled out.** Even granting the unmeasured cases their most helpful possible values cannot produce a passing recipe.
- **Open.** Neither conclusion is justified. With an unbounded missing value the optimistic check deliberately gives that case extra freedom. Grey territory can still be impossible.
- **Search incomplete.** The resource limit prevented a conclusion. The reader never turns an unfinished check into a finding.

The blue interval shows which exact readings would establish a pass even if the remaining values were unfavorable. Stripes rule out all blends. Grey calls for more information. For an unbounded entry the visible axis is a window. You can type a value outside it. A preview never enters the record on its own. **Record** updates the current table. **Undo** returns to an earlier local step, including an import, up to twelve steps.

**Why this order?** explains the suggestion and lets you inspect the largest earlier error or widest interval. Ranking learns from agreement with exact readings so far. The order uses guesses. None of them are proof inputs.

**Map two readings** takes any two bounded unresolved cases. Choose axes, select a point or enter both readings. Read off a fixed recipe in the blue area, the reason an excluded point fails, and the remaining range on the vertical axis. The exact fields take precedence over display precision. A geometric area has no assigned probability.

**Find lowest-cost tests** checks both the price of a possible pass and the price of a possible rejection among single readings and pairs. It is available with finite bounds on up to 64 unresolved readings in 2,048 total cases. A minimum requires both a working example and exclusions of every cheaper option. When the proof is incomplete you may see a candidate, a lower bound, or no conclusion. An excluded outcome means no request of this size can establish it. A favorable example does not guarantee the readings you will get. Three inexpensive tests could beat the best pair.

## Hand off a reading

Use **Request reading**, **Request both**, or **Request** on a specific cost option. The resulting CSV includes the selected IDs, the method name, a blank field and a code identifying the original study setup. No observations, earlier estimates, limits, illustrative answers or decision regions are sent. Second Wind never contacts anyone.

1. Give the person taking the measurement the file and the physical instructions they need. Use nonidentifying IDs. Ask them to preserve the names and fill in only the blank estimates.
2. Open **Add results** or drop the returned `.readings.csv` onto the workspace. Review the changes before applying them. Rows join by ID, so order can change.
3. For a trusted local edit you may paste two columns, `id` and the exact method name. This lacks the setup check. The notebook inbox requires the complete three-column request.

The code identifies the observations, costs, limits, method names and earlier columns. It intentionally stays the same as incoming ranges narrow. It cannot authenticate the sender or restrict which valid case IDs a person returns. A new result must lie inside the earlier range. If a reading contradicts a bound, correct the source, review the consequences, and use a new study name for a changed setup.

## Save, check and resume

**Save table** includes all readings. Save it before leaving the page or switching notebooks. Open that table with **Use my data** to resume. **Save proof** stores the arithmetic supporting this result. Paired and cost views have their own proofs. Proofs may reveal case IDs, signs, thresholds and example values. Only the request CSV is intended for a blind handoff.

**Check proof** accepts a saved proof and its matching table. Open `Start.html#check` to go straight to the checker. It can also use the current table. A successful verification confirms the inequalities, the initial decision, and when included the decision boundaries or the cost of the suggested options. Authentication, provenance, ranking quality and external validity are outside that check.

In the running app, switch to **My research → Next measurement** to save a study to the notebook. This stores **all measurements and the proof** in the local append-only journal. A notebook backup includes them. The generated project brief omits the full measurement table. An external reviewer can verify a result with the saved CSV and proof. Large notebooks may exceed the reader's single-file import limits. Back up the local state before changing versions.

To watch a study, put `bench.screen.csv` in a watched folder and save its returned request as `bench.readings.csv`. Keep the same base name. New files must be stable on successive scans. The reader checks the table before replies, records changes and creates a trial on a conclusive result. No scheduled service is installed. Close the app or stop the process to stop watching.

## Keep the result on new cases

In **My research**, save a passing study, then open **Open measurements** from its project. Choose **Check on new cases** and load the complete follow-up table. **Save follow-up to notebook** stores the table and the results for these exact shares. The original pass remains in the record. If a later comparison misses, the project shows both facts. Changing the study later labels that comparison as evidence about an earlier recipe.

For unattended intake, expand **Watch for a follow-up** on the saved project. Give the file exactly the suggested name, including the code before `.later.csv`. The code depends on the original data and the fixed shares. The reader rejects a file for an unknown recipe. A withdrawn or challenged source stops supporting its linked follow-ups. The original and each follow-up are included in private backups.

## Command line

Use Python 3.11 or newer in the project folder. The following example uses the supplied illustrative table. Choose fresh output paths each time. The commands never replace existing files.

```sh
python3 -B -m secondwind screen examples/calibration.csv --ask study.readings.csv --proof first.proof.json
python3 -B -m secondwind screen examples/calibration.csv --verify first.proof.json
python3 -B -m secondwind screen examples/calibration.csv --pair A7 B2 --proof map.proof.json
python3 -B -m secondwind screen examples/calibration.csv --design --proof price.proof.json
python3 -B -m secondwind screen examples/calibration.csv --design --goal reopen --ask proposed.readings.csv
```

After a reply, use the original table and follow-up file to save a new version. This example assumes the reply settles a pass.

```sh
python3 -B -m secondwind screen examples/calibration.csv --answers study.readings.csv --save next.screen.csv --proof next.proof.json
python3 -B -m secondwind screen next.screen.csv --verify next.proof.json --later examples/calibration-check.csv
python3 -B -m secondwind --db .state/notebook.sqlite3 watch --inbox .state/inbox
```

Use `--case ID` to investigate any unresolved case, `--batch 4` for a multirow request, or `--skip-window` to skip only the one-dimensional range calculation. The follow-up requires distinct IDs, exact values for the incoming method, the same method names in order, the same group names and the same kind of limit. Specify the thresholds before reviewing new outcomes. A passing singleton or equal-weight average weakens the case for using a more complex recipe.

[Why the proofs work](decision-map.md) · [Experiments and limitations](measurement-results.md) · [Notebook guide](use.md)
