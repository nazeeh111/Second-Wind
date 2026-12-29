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
