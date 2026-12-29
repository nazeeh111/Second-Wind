# Working with Second Wind

**Numerical estimates.** [Prepare your own table](partners.md), preserve the exact proof and test new methods or later measurements.

## Three ways in

- The portable reader generated with `python3 -B -m lab.edition` includes only public examples, model weights and local interaction logic. It can rank a private packet file in the current window. Export a selection or a project draft before closing. It has no background watcher.
- [Open Second Wind.command](../Open%20Second%20Wind.command) opens the editable Mac application. The Python process and WebKit window communicate over pipes. If the Swift compiler is missing or compilation fails, the launcher selects the loopback edition. Keep the launcher window open while using it.
- For the editable browser version run `python3 -B -m secondwind serve --port 0`. For help use `python3 -B -m secondwind --help`. Everything needed for the core application is included with Python 3.11 or newer, including SQLite and zlib in the usual distribution. Use the browser option if your Mac does not permit the unsigned local launcher.

The private notebook is `.state/notebook.sqlite3` in the current directory. The example notebook lives in `.state/examples-v1.sqlite3`. Each has its own records. Select **My research** before adding personal material. Use **Export notebook** for a portable JSON event archive. It contains everything in that notebook, including superseded facts and any raw packet readings. The file is plain text. Keep it private. A verification digest detects accidental changes but does not authenticate authors.

## Rescue a paragraph from a paper

Open **My research** and use **Import records**, or place a searchable PDF, plain-text note, RIS reference or Markdown memo in the watched folder. Try the supplied [report](../output/pdf/Second-Wind.pdf) to start. A PDF becomes a set of local, unreviewed page references. The original file stays in place. Each reference records the filename, page number and digest of the PDF. Text extraction uses PDFKit with Swift on macOS, or an installed `pypdf` on other systems. Swift may take longer on the first run. The text path is optional. All other formats and the research engine work without an added Python dependency.

1. Choose **Evidence → Find unfinished work**. The reader looks for explicit English phrases indicating a failed attempt, abandoned design, unresolved question or limiting condition. It shows the strongest matching passage it found per source, up to 40 recent sources at a time. It can misread negation, table text and the outcome of a later experiment. Open the underlying page to verify the wording.
2. In the supplied report, find the negative result about adaptive representation choice on page 6. Choose **Draft a project**, enter a title and field, and edit the observation. This creates a project only after you save. For a different passage, open any active unreviewed lead and select **Draft a project** there.
3. Choose **Look for connections** to inspect candidate explanations and conditions. Review each measurement before using it. Add any reusable measurement separately. The source text itself never counts as a reading.
4. Reopen the project. Its original lead stays linked. A withdrawal or challenge shows a warning while preserving the research question. A reviewed measurement linked to that source loses its support.

The command `python3 -B -m secondwind passages` returns the same suggestions. A searchable, unencrypted PDF may contain at most 120 pages, 8 MB of file data and 1.5 MB of extracted UTF-8 text. No OCR, external document service or attachment collection is used. Empty pages are listed in the import receipt. A paper with no embedded text requires a checked text export. Long pages can be split into several references. Use the original for page layout, units and figures. An export of the full notebook includes extracted text and may carry third-party material. Share only what you are authorized to share.

## Take one project to a meeting

Open a project and select **Project brief** in the sidebar. Preview the saved status, observation, rival, stopping conditions, compatible evidence paths, recorded tests and unresolved questions. Select **Save Markdown** to keep a readable `.md` file. This works in both editions on the current saved project. Return to the latest view and leave any temporary withdrawal preview before exporting.

The note contains linked source details, which can include private text. Check the preview before sharing. Unrelated projects, suggestions from unreviewed literature, unsaved quality filters and raw packet or photometric arrays are left out. For a restorable archive use **Export notebook** instead.

In a terminal, `python3 -B -m secondwind brief PROJECT_ID` writes Markdown to standard output. Add `--as-of YYYY-MM-DD` or `--through N` for an earlier cutoff. A project brief is intended for reading. Save the original notebook if you need the measurements that make the next automatic check possible.

## Reopen archived observations

A later period, transit center and duration can turn an old collection of brightness measurements into a new test. Use [the public data walkthrough](../REPRODUCE.md#recheck-a-real-observation) to reconstruct the original nine sets of measurements locally. The repository contains no raw telescope or station observations. In the editable notebook, timing solutions for matching targets are evaluated automatically. A withdrawn source can remove the basis for that particular test. On the command line, use `recheck` after importing files.

For your own data, copy the structures of the two files and use their exact filename suffixes.

- `.light.json` has `id`, `title`, `date`, `source`, `target`, `band` and `points`. Each point is a two-element array with a full barycentric Julian date in days and the magnitude. Use 12 to 400 strictly time-ordered, prequalified observations in a single band. Keep the unfiltered original separately.
- `.orbit.json` has `id`, `title`, `date`, `source`, `target`, `planet`, `period`, `epoch` and `duration`. All three numbers are in days. The epoch is a full barycentric Julian date of the transit center. The duration is the time between first and last contact. Use a complete solution and consistent time standards. No automatic time-scale, light-time, clock or band conversions take place.
- Use exact target IDs. Distinct planets around one star can each be screened. To compare revisions for a particular planet, use the identical planet label and a new record ID. In an open notebook, a disagreement that separates two predicted windows at the earlier reference time is reported. Neither timing is silently substituted for the other.
- Dates on sources determine when a record is available. A computed result is filed on the date of execution. The example uses year-end if only the publication year is represented. Replaying an earlier record can show that a test was available before it was run.

The [screen specification](sky-plan.md) lists boundaries and controls. Computation is limited to the stored timestamps, magnitudes and orbit numbers. No imported program runs. This small screen ignores heteroscedastic measurement errors, correlated variability, changing orbital periods and detailed transit shape. Review data quality and timing conventions before any scientific interpretation.

## Replay a schedule update

Use a map that explicitly links the correct planet and target, such as the [nine scheduled systems](../examples/targets.csv). After obtaining the verified observation files with `python3 -B -m lab.observations --download`, try the following.

```sh
python3 -B -m secondwind --db .state/clock-study/notes.sqlite3 import .work/observations/hip-11397.light.json
python3 -B -m secondwind --db .state/clock-study/notes.sqlite3 scan --timings examples/targets.csv --schedule .work/observations/clocks.json
python3 -B -m secondwind --db .state/clock-study/notes.sqlite3 brief hip-11397
```

Use `serve --port 0` instead of `scan` with the same options to inspect the results in a browser. **Compare the changes** checks every combination of the three timing inputs. Only complete source solutions can enter the journal as clock-driven tests. Disagreeing outcomes from different sources are shown together. A pass on one route can coexist with a later miss.

For ongoing reading use `python3 -B -m secondwind watch --timings examples/targets.csv --schedule latest`. The literal option `latest` opts in to an external check of the [public third-party repository](https://github.com/fran-zuch/ttv-prioritisation). It reads the index at startup, then every six hours while the process is running. An updated file can be up to 48 MB. The software downloads the full schedule when needed, compares its byte count and Git identifier to the index, then matches the local list offline. It sends no search terms or target names. It neither signs in nor creates a service. An outage or missing planet cannot revoke an existing solution. The latest file can omit a target or a change since the previous scan. Use a reviewed local extract for an exact replay.

The reader accepts only unambiguous rows for the exact names in a user-selected CSV map. Each row must use a unique schedule name, the corresponding target from the observation file and the planet label as used on the source. The label and schedule name can differ only by spaces. Check these bindings before use, particularly in multi-star systems. The current projection assumes a linear orbit and treats schedule epochs as comparable full barycentric Julian dates. A flagged transit timing variation prevents automatic registration. A zero flag alone cannot establish a stable orbit. Check the original time convention and uncertainty independently. See the [source investigation](clock-audit.md).

## Take a paper from suggestion to measured claim

Import [the readout question](../examples/readout.wind.md) and [this literature reference](../examples/readout.ris) into **My research**. These are a reconstructed engineering question and a paraphrase of an [instrument paper](https://arxiv.org/pdf/1908.03095#page=4). Open the project and look under **Numbers to verify**. The sample rate in the paper is only a candidate. The project remains waiting.

1. Open the suggested paper. Select **Record measurement**. Review the linked primary source, including the apparatus and units.
2. For this example, record the reported digitizer sample rate of `250` in `MS/s` and the condition `facility=VERITAS`. Add your own explanation of what was measured. The form leaves the reading and conditions blank so that a desired requirement cannot become evidence by accident.
3. Save and inspect the new route. Try withdrawing or challenging the original literature lead. The dependent measurement becomes inactive, and later results with no remaining support are shown as such. Restoring the source can restore the route. Correct an individual reading by withdrawing its own record and entering the replacement under a new ID.

The reading links back to the exact lead through `from_lead`. A report about an article and a local replication have different provenance. Record the latter as a separate measurement. Corrections persist in the local journal, including for imports that later turn out to be incorrect.

## A full intervention, starting with two failures

In the editable app choose **My research → Retry lab → Try a simulated packet**. Save the failed trial, return to the lab and enable both local methods one at a time. Each registration triggers a new check. Change the assumptions with **Test without this**. The original packet remains unchanged. The illustration uses a seeded random walk and a 96-byte budget. The real Shunyi experiment is preserved as a [measured comparison](../examples/shunyi.trials.csv).

The watcher performs up to four pending calculations on each pass. Other physical experiments require user-provided results. To try the simulated sequence from a terminal, use a separate notebook and a fresh project directory.

```sh
mkdir -p .work
python3 -B -c 'import json; from secondwind.experiment import simulated_packet; print(json.dumps(simulated_packet()))' > .work/simulated.json
python3 -B -m secondwind --db .state/replay.sqlite3 try .work/simulated.json --budget 96 --record simulation
python3 -B -m secondwind --db .state/replay.sqlite3 enable positions
python3 -B -m secondwind --db .state/replay.sqlite3 enable scale
python3 -B -m secondwind --db .state/replay.sqlite3 without method.positions.v1
```

## See what changed

A private notebook with saved records opens on the project list. **Recent changes** links to the affected projects. **Activity** keeps the recorded arrivals and their supporting material. Open a record, select **Replay here**, then **Compare with latest**. This compares two cuts of the journal using one availability date. A paper with an old publication date that arrived after the chosen record can now appear in the difference. Changes in recorded tests are visible even if the overall verdict stayed the same.

In a terminal, after the simulated replay above, `python3 -B -m secondwind --db .state/replay.sqlite3 since 6` compares the first six records with the current state. The result separates new supporting IDs, new tests, tests that lost their support and reading suggestions. Use `--earlier YYYY-MM-DD` and `--as-of YYYY-MM-DD` to compare different dates as well. `changes EARLIER LATER` instead uses every entered source on both sides and varies only the effective date. Compare a saved revision when the distinction matters.

On startup the program reevaluates the archive using today's date. Leaving the program closed suspends feed reads and computations. Historical arrival notices reflect their original time. To study an expiry that passed while the app was closed, compare dates from the terminal.

## Use your own lab records

A project can be a failed **experiment**, rejected **design**, unresolved **question** or unfinished **discovery**. Save the observed fact independently of the cause you suspect. If possible, state a rival mechanism and an outcome that would change your mind. Without quantitative conditions the system can watch for possible connections but cannot mark a test passed.

Choose **New project**, enter the observation, and select **Look for connections**. The live app recognizes simple explicit comparisons such as `latency <= 3 ms` or `power at most 2 W`. These are draft suggestions. Check them before adding them. An article that mentions a matching number is still a lead. Review its methods and uncertainty before entering a measured or reported claim.

An editable [Markdown project](../examples/station.wind.md) can also go into the watched folder. Use the exact suffix `.wind.md`. Plain Markdown and text files become possible sources instead. To replay a full field example, import these in order.

```sh
python3 -B -m secondwind --db .state/field.sqlite3 import examples/station.wind.md
python3 -B -m secondwind --db .state/field.sqlite3 import examples/instrument.ris
python3 -B -m secondwind --db .state/field.sqlite3 import examples/measurements.csv
python3 -B -m secondwind --db .state/field.sqlite3 show seismic-network --as-of 2025-01-09
python3 -B -m secondwind --db .state/field.sqlite3 import examples/field-test.json
python3 -B -m secondwind --db .state/field.sqlite3 changes 2025-01-09 2025-01-11
```

The field measurements here are illustrative. The papers in the RIS file are real. The first receiver has a good clock and a second has low power draw. These cannot be merged. Once a measurement on the first receiver meets the remaining requirement, the assembly is testable. Its final measured skew still misses. That disagreement is the useful result.

### Expressing conditions

| Input | Meaning |
|---|---|
| `clock_skew <= 100 ns` | The entire measurement interval must be at most 100 nanoseconds. |
| `power = 0.90..1.10 W` | Report a closed interval. It need not be a statistical confidence interval. |
| `environment=underground` | An exact operating condition. Use consistent keys and values. |
| `same=station` | All needs in that group must be supplied by the same system ID. Without a declared system, only the same record can supply that group. |
| `## Needs` | Required together. A `## Route NAME` heading adds one alternative set. Every route also has to meet the common needs. |
| `## Accept` | Targets for the combined test. If omitted, the tested route supplies them. |
| `## Salvage` | Measured results retained from an unsuccessful idea. Include a source. They can support another project. |
| `## Requires` | Prerequisites for a reusable result. A dependency loop cannot support itself. |
| `excludes = id-one, id-two` | Listed sources cannot be combined with this design or component. |

Metric IDs use lower-case letters, numbers, underscores, hyphens, dots or colons. They identify a quantity, not a word resemblance. Unit conversion covers the explicit multiplicative scales in [schema.py](../secondwind/schema.py). Unknown units must match exactly. No temperature offset, log-scale or currency conversion is inferred. Context values are exact, case-sensitive text. Scope every claim to an appropriate setup. Without a same-system group, independent results can suggest a joint experiment. They cannot count as a successful joint trial without its own observation.

### Four-cell comparison

Use **Combinations** or import [a .trials.csv table](../examples/shunyi.trials.csv). Use one controlled input per case and the same units, target, protocol and interventions across its rows. `base` is the original. `a` and `b` are the two changes made separately. `both` is the joint trial. Supply original and individual rows first if the combination has not been tested.

Second Wind reports the sum-of-changes prediction, the additional improvement on the declared scale and whether both interventions were necessary at the target. A positive extra improvement and a threshold crossing are different conclusions. Disagreeing repeated readings in a cell block the comparison. Put true replicates in distinct cases, or resolve and document the discrepancy. Trials with the wrong units or protocols form separate groups. In the current version the analyst asserts that the input was held fixed. The application cannot establish that by itself.

Open cases can use up to nine completed matched cases in the same study, ranked by the absolute differences in their three controls. The similarity-weighted fraction of prior joint wins orders candidates. The source IDs are exposed in the CLI output. This estimate has no established calibration. A challenge or withdrawal removes the associated precedent on the next calculation.

## Plan across a laboratory

In the **Notebook** view, choose **Plan measurements**. The tool proposes readings at the limits of unmet requirements and replays them against waiting and partly supported projects. Select **One reading**, **Up to two** or **Needed together**. Selecting a project opens its full evidence path. In a live notebook **Record actual value** starts a new measurement form with the value deliberately empty.

In the examples, the module recorded as `roof491` has documented area and efficiency. Three illustrative design decisions depend on what happens next. A mass at 24 kg would open a frame test. Retaining 90% of output after 1,000 hours of damp heat would open a durability review. Only both on the same device would also open the proposed remote station test. The requirements are invented for the demonstration. No mass or retention result is asserted.

The ranking counts distinct projects opened by the same hypothetical measurements. It does not predict whether those values are obtainable, how much the experiments cost or whether a project would pass its final trial. When no device has been named the pair assumes one new setup. Known IDs remain separate. The engine checks single readings as well as the pair before attributing any project to both. A current search can consider up to 80 waiting or partly supported projects, up to 16 proposed boundaries and 3,200 project checks. The single-project proposals that supply those boundaries are bounded too. Some alternatives may be absent. This is a list of verified conditional possibilities, with no guarantee of a global optimum.

Use `python3 -B -m secondwind agenda` for the private notebook or supply `--db` before the command. The terminal output contains every retained scenario, the supporting records and which hypothetical readings each project used. `--through N` and `--as-of YYYY-MM-DD` restrict the evidence available to the calculation. Hypothetical results never enter the database.

## Watching and reviewing evidence

Run `python3 -B -m secondwind watch` for the folder reader alone, or `python3 -B -m secondwind scan` for one pass. The editable interfaces already watch the inbox. Use only one watcher per directory. Put a complete file in the inbox with a new record ID or finish writing outside the folder and rename it into place. The watcher waits for an unchanged file stamp across two scans. It ignores hidden files and symbolic links. Failed imports expose an error and are retried. Each file is transactional. Identical IDs with identical content are idempotent. Reusing an ID for different content is an error.

- **Numbers to verify** lists phrases whose apparent quantity and unit could matter. Nearby text can describe a goal, simulation or failure. Record the evidence explicitly after reading the source.
- **Direct matches** use text overlap and corrections. **Across fields** shows additional mechanism matches. Keep or dismiss a suggested lead to change local retrieval. Feedback cannot convert it into a measurement.
- **Learned connections** lists the earlier review or passing trial behind a suggestion. A passing plan can contribute only a source shared by every enumerated passing route. A screening flag in photometry cannot teach itself. A withdrawal, challenge or equally successful alternative can remove a suggestion.
- **What would change the decision?** reports bounded hypothetical reruns, including prerequisite measurements. The UI never saves the hypothetical values as observations. Fill in what was actually measured, with the right context.
- **Record a test** binds a verdict to the selected support set. A pass needs every target. A definite miss fails the tested route. Different results on the same route, or a challenge to trial evidence, require review.
- **Test without this** previews a withdrawal. **Withdraw** appends a correction to the history. **Reverse withdrawal** in Activity can restore a source. These actions do not securely erase the data.
- **Replay** applies a prefix of the local journal. `--as-of YYYY-MM-DD` filters by the source's available date. Combine it with `--through N` to exclude late arrivals. The displayed timeline is a guide to the full archive and may name future steps. The selected evidence calculation uses only the selected prefix. The retrieval model itself remains current.

## Literature feeds

To opt in to a [public daily papers mirror](https://github.com/AtharvaDomale/Daily-HuggingFace-AI-Papers) run `python3 -B -m secondwind serve --feed daily`. To request an [arXiv Atom category](https://info.arxiv.org/help/rss.html) use `--feed physics.ins-det`. The two flags can be repeated. The running app reads immediately and checks every six hours. It does not upload your notes or send a keyword query. The provider can see ordinary request metadata and the category. A feed outage does not retract existing records. A gap in monitoring can miss announcements. Use saved Atom, RSS, RIS, Markdown or JSON files for backfill. The live daily feed worked during development. The arXiv network route returned HTTP 403 here. Local Atom and RSS imports were tested.

These are leads. Neither a feed nor a local abstract can execute an instruction. A structured local import can add measurements, register the built-in methods or withdraw records, so use trusted exports and review the file first.

## Rank your own archive

In **Trial priorities**, choose **Rank my packets**. Supply a local JSON array or JSONL file like the one generated with `python3 -B -m lab.demo_queue`. Each entry has an ID, 128 signed 16-bit integers in `words`, a byte `budget` and `old_minimum`, the smallest observed result over the original 30 methods. A browser file is scored locally. Keep the original data for retesting. Only packets containing −32768 as a missing marker, with a 96-byte target and an original minimum above 96, belong to this model's operating range. Exact duplicates are skipped. The live interaction queue also skips packets when all present readings have no common integer divisor above one. Scale would change nothing. The original research comparison retains its fixed population for audit.

```sh
python3 -B -m lab.demo_queue
python3 -B -m secondwind prioritize .work/simulation.jsonl --objective interaction --slots 5
python3 -B -m secondwind prioritize .work/simulation.jsonl --objective repair --slots 5
```

A ranking is a choice of what to investigate. It assumes the supplied original minimum is accurate. It never awards success. Use the actual experiment to measure that. The interactive study uses all recorded cases, including three repeated payloads, to preserve its specified denominator. The report gives the distinct-payload check as well.

## Follow a model through time

Open **Trial priorities** and choose **Forward replay**. This view uses all 898 eligible packets from a later year at eight stations. It compares the ranking for interactions with the original ranking for first repairs. Both objectives were learned from 414 failures in the year starting in March 2014. All temperature, pressure, wind and pollutant channels follow their recorded device formats.

Change **Learn from** to simulate using 80 experimental slots in the intervening year. Both rankings update from the same chosen cases. Computing the updated repair order was an exploratory check added after the primary results. Choose **All strategies** to see the earlier and later payoffs, including the effect of random feedback. The table counts the interaction list across every station at the selected review percentage. It also compares the model with a simpler method given the same feedback. Selecting a square shows the measured sizes for that specific input.

The initial comparison uses a different, reverse-calendar split and includes repeated payloads. **Rank my packets** uses the original 501-case model. It never uploads your readings or retrains from the evaluation controls. The chronological checkpoints remain available separately for inspection and replication.

## Data recovery

A notebook is an append-only SQLite file. Keep the original notebook and a separate export before updating software. To restore, import a verified export into a new empty database and compare `list` and the archive digest. Unsupported schemas are rejected before a migration can write data. If an operation is interrupted, inspect Activity or `export` before trying again. An already committed ID is not a new job. For a very large notebook keep the SQLite file as the authoritative backup. The convenience importer limits a batch to 5,000 events and a file to 8 MB.
