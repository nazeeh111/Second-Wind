# Reproduce the checks

Use a clean checkout and Python 3.11 or newer. The app and numerical algorithms need only Python's standard library. The reference runs used CPython 3.14.7 and zlib 1.2.12. Other encoders or floating-point summation orders can change measurements or fitted values.

## Check the source distribution offline

```sh
python3 -B -m unittest discover -v
python3 -B -m lab.edition
python3 -B -m lab.demo_queue
python3 -B -m secondwind prioritize .work/simulation.jsonl --objective interaction --slots 5
```

The generated reader is `Second Wind.html`. The simulation uses a seeded random walk, a missing marker and a coarse integer scale. It tests a genuine encode and decode but carries no data from a sensor. Use `node tests/interface.cjs` after building the reader to exercise both the offline JavaScript and a local Python child process. Supply Node.js 24 and jsdom 29 on the module path. Tests of PDF intake require Swift with PDFKit on macOS or `pypdf`. `python3 -B -m tests.loopback -v` additionally tests a temporary loopback port if permitted.

## Prove which measurements matter

Run these checks from a clean copy. The first commands are offline. The examples are authored illustrations. Node 24 is sufficient for the numerical and isolated worker checks. The interface tests use jsdom 29 on the module path.

```sh
python3 -B -m secondwind screen examples/calibration.csv
python3 -B -m secondwind screen examples/calibration.csv --pair A7 B2
python3 -B -m secondwind screen examples/calibration.csv --design
python3 -B -m unittest tests.test_early tests.test_regions tests.test_design tests.test_followthrough tests.test_replication tests.test_screen_http tests.test_screen_workflow tests.test_replay_sources
node tests/screen.cjs
node tests/regions.cjs
node tests/design.cjs
node tests/check_receipts.cjs
node tests/worker.cjs
node tests/screen_ui.cjs
python3 -B -m lab.decision_chart
```

### One verifiable archived case

```sh
python3 -B -m lab.relive --download
node tests/relive.cjs
base=.work/arrival/replay-2
python3 -B -m secondwind screen "$base/study.screen.csv" --verify "$base/cost.proof.json"
python3 -B -m secondwind screen "$base/study.screen.csv" --verify "$base/study.proof.json"
python3 -B -m secondwind screen "$base/study.screen.csv" --answers "$base/study.readings.csv"
python3 -B -m secondwind screen "$base/after.screen.csv" --verify "$base/after.proof.json" --later "$base/other.screen.csv"
```

Open the generated `Open replay.html` in this folder. The first two verifications need only the partially known table. They do not read the returned values. A request with two blank spaces goes in `request.csv`. The next check uses the archived reply for this exact panel. The final check holds its weights fixed. The recipe misses the lower group in the follow-up. The replay refuses to overwrite different files. Choose a fresh directory with `--out` after modifying the reader. The generated files carry actual source predictions. Do not publish that directory.

### Full measurement studies

Every source belongs to the pinned [JARVIS leaderboard revision](https://github.com/usnistgov/jarvis_leaderboard/tree/57afc55f94c8a6f4562f73a3173968cd4b2f83b1). Only `--download` contacts the source. Supply `--folder PATH` instead on the Python input and reconstruction steps for a prefilled local archive. Name each ZIP by its full Git blob identifier followed by `.zip`, as in the [first](docs/arrival-sources.json), [curve](docs/arrival-labs.json) and [follow-up](docs/transfer-sources.json) manifests. Check the identity and uncompressed size before reading. No upstream code is executed. The default cache is `.work/arrival/sources`.

Run these steps in order. They regenerate results in place. Keep the ignored unrounded inputs, requests and intermediate traces local. Use `python3 -B -m lab.precision` on a clean checkout with the pinned sources to repeat the original-decimal check without recreating all the traces.

```sh
python3 -B -m lab.early_study --download
python3 -B -m lab.transfer_screen --download
python3 -B -m lab.arrival_audit
python3 -B -m lab.arrival_audit --transfer
node tests/screen.cjs --study
node tests/screen.cjs --transfer
python3 -B -m lab.arrival_audit --verify-browser
python3 -B -m lab.arrival_audit --verify-browser --transfer
python3 -B -m lab.region_study
node tests/regions.cjs --study
python3 -B -m lab.region_study --verify-browser
python3 -B -m lab.design_study
node tests/design.cjs --study
python3 -B -m lab.design_study --verify-browser
node tests/check_receipts.cjs --study
python3 -B -m lab.precision
for n in 1 2 3 4 5 6 7 8
do
  python3 -B -m lab.relive --case "$n"
done
node tests/relive.cjs --all
```

The study files store aggregates and identities of the private transcripts. The browser arithmetic is checked on 228 and 1,024 reconstructed starting tables across the two information regimes. The follow-up checks cover 136 paired maps and 802 decisions about pricing singles and pairs, totaling 2,190 certificates. The plans are local records with no independent time seal. [Results, sources and limitations](docs/measurement-results.md) · [How to read a certificate](docs/decision-map.md)

## Recheck the combinations of estimates

The [quick check](docs/four.md) uses archived forecasts from [Lago et al.](https://doi.org/10.1016/j.apenergy.2021.116983). Use a writable source checkout. The default demo runs offline. The download flags request only the pinned public inputs and send no notebook information. Keep the raw CSVs and derived proof transcripts under the ignored `.work/` directory.

```sh
python3 -B -m lab.demo_partners
node tests/partners.cjs
python3 -B -m lab.verify_four --download
python3 -B -m lab.demo_partners --folder .work/partners/data
```

The first demo is constructed. The second reads 672 earlier and 672 later observations from France. In both, the journal moves from a proven failure to a blend needing four methods. The optimizer can return large exact ratios. The [report](docs/four.md) gives smaller integer recipes, checked separately. The real example's later pass also had three passing individual members.

For a complete rerun of the five-market study, continue in the same checkout. The first command uses the [pinned input list](docs/partners-inputs.json). The later commands are offline. Prepared summaries are compared byte for byte instead of being silently replaced. The full run may take several minutes. Use Node.js 24 for the second implementation. It needs no third-party modules.

```sh
python3 -B -m lab.partner_study freeze --download
python3 -B -m lab.partner_study score
node tests/partners.cjs --study
python3 -B -m lab.library_study
python3 -B -m lab.minimal_study
python3 -B -m lab.library_audit
python3 -B -m lab.four
python3 -B -m lab.four_chart
```

If you already have the five original CSVs, put them in `.work/partners/data` with their original filenames and omit both `--download` flags. An alternative folder can be passed with `--folder PATH` to the Python study and checker commands and as the path after `--study` to Node. The proof transcripts still live under `.work/partners`. Changing the observations, forecasts or reference after freezing a decision invalidates the comparison.

The independent verifiers check 1,533 pairs, 1,820 full or partial libraries, 352 arrivals after failure, 42 transitions requiring more than two methods across two orderings and all 130 complete blocks. Reversing the method order reuses the same data. Review the [pair protocol](docs/partners-plan.md), [library protocol](docs/library-plan.md), [post hoc minimum tests](docs/minimal-plan.md) and [limitations](docs/four.md).

## Recheck a real observation

These commands fetch nine original public NStED observation tables and a pinned public observing schedule. No local observations, query terms or project names are sent. The retrieval procedure checks each file against the saved digest before preparing local inputs. If you already have copies, use `python3 -B -m lab.observations --folder PATH` with the original table names and `outputs_20261228.csv`. Generated inputs are kept in the ignored `.work/observations/` directory.

```sh
python3 -B -m lab.observations --download
python3 -B -m secondwind --db .work/stellar.sqlite3 import .work/observations/hip-98505.light.json
python3 -B -m secondwind --db .work/stellar.sqlite3 scan --timings examples/targets.csv --schedule .work/observations/clocks.json
python3 -B -m secondwind --db .work/stellar.sqlite3 brief hip-98505
python3 -B -m secondwind --db .work/stellar.sqlite3 scan --timings examples/targets.csv --schedule .work/observations/clocks.json
```

The saved study initially waits for a clock. The dated schedule selects four measurements across three transits with a mean dip of 32.63372 millimagnitudes. Repeating the scan adds no records. The [source audit](docs/clock-audit.md) explains the two different timing investigations and the need to treat the third-party plan as a lead for human inspection.

## Rebuild models and engineering results

The text model can be rebuilt offline from the authored vocabulary and document statistics. The remaining numerical steps require public inputs. Commands regenerate files in fixed locations. Use a separate checkout. Running all encodes and independent decodes may take hours.

```sh
python3 -B -m lab.language
python3 -B -m lab.prepare --download
python3 -B -m lab.years --assemble .work
python3 -B -c 'from lab.followup import assemble; from pathlib import Path; assemble(Path(".work"))'
python3 -B -c 'from lab.external import assemble; from pathlib import Path; assemble(Path(".work"),download=True)'
python3 -B -m lab.train
python3 -B -m lab.evaluate
python3 -B -m lab.resume
python3 -B -m lab.triage fit
python3 -B -m lab.triage evaluate
python3 -B -m lab.robustness
python3 -B -m lab.external
python3 -B -m lab.audit
python3 -B -m lab.units_audit
python3 -B -m lab.years
python3 -B -m lab.screen_later
python3 -B -m lab.forward train
python3 -B -m lab.forward freeze
node tests/chronology.cjs
python3 -B -m lab.next_year
python3 -B -m lab.forward_audit
python3 -B -m lab.feedback_control
python3 -B -m lab.matched
python3 -B -m lab.calendar_reader
node tests/feedback.cjs
```

The measurements in [the original plan](docs/protocol.md) and the [follow-up plan](docs/forward-plan.md) are separate. The later evaluator checks a [commitment to the scores and selections](results/chronological/frozen.json) before trying new representations. If another runtime changes a comparison file, inspect it separately. The additional repair ordering and nearest-neighbor refits were defined after the main scores. The release contains the [result summaries](results/) and the [per-case processed scores](secondwind/data/chronology.json). Source records and intermediate CSVs stay outside Git.

## Recover the full historical comparison

The schedule replay above works directly from the pinned public files. The 2018 comparison also requires transcribed table inputs. To repeat it, use [McDonald & Kerins, Table 1](https://arxiv.org/pdf/1803.06187#page=2), retaining only the nine HIP numbers listed in [targets.csv](examples/targets.csv) in that order. In `inputs/orbits.csv` use headers `hip,name,epoch_bjd,period_days,duration_days`. Use the planet labels from the map and add 2,450,000 to the printed epochs. The earlier comparison file `inputs/clock-sources.csv` uses `hip,name,epoch,period,duration,epoch_error,period_error,duration_error,source` with full Julian dates, days, and the primary sources in [the plan](docs/clock-plan.md). Include HAT-P-2 b and WASP-18 b. Restore the earlier 2,400,000 origin for HAT-P-2 b. Record the source URL in each row. The reader treats all dates numerically as supplied.

```sh
python3 -B -m lab.photometry --download
cp .work/observations/clocks.json inputs/schedule-2026-12-28.json
python3 -B -m lab.sky
python3 -B -m lab.epoch
python3 -B -m lab.schedule_check
python3 -B -m lab.clock_diagnostic
python3 -B -m lab.clock_sources
python3 -B -m lab.sky_examples
node tests/sky.cjs
node tests/clocks.cjs
```

In a research checkout with both studies rebuilt, `python3 -B -m lab.cases` prepares the extended examples and `python3 -B -m lab.edition` regenerates a local reader with the study data. Use a new working directory for experiments. Keep all resulting observation files local.

## Optional retrieval benchmark

See the [source terms](inputs/README.md) before downloading the MIR test and development records. Only aggregate outputs are part of this repository. The experiment used a restricted candidate pool and was never a full reproduction of the upstream benchmark.

```sh
python3 -B -m lab.retrieval --download
python3 -B -m lab.experience
python3 -B -m lab.release_retrieval
```
