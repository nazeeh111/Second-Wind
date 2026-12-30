# Second Wind

**Keep the reason you stopped. Find out when it changes.**

A local research notebook for failed experiments, abandoned designs and unanswered questions. A researcher records the observation that stopped a project, competing explanations and the conditions that would justify a retry. When new work arrives, Second Wind checks what changed, which sources matter and what still needs measuring.

[Ten-page research report](output/pdf/Second-Wind.pdf) · [Use your own data](docs/use.md) · [Experiments](docs/results.md) · [Model cards](docs/models.md) · [Reproduce](REPRODUCE.md)

## Which test could bring an idea back?

Open **[Start.html](Start.html)** from an extracted copy of the project. [Download the source ZIP](https://github.com/nazeeh111/Second-Wind/archive/refs/heads/main.zip) and open it from the folder containing this README. It works locally in a recent browser. Choose **48**, **50** or **53** to see how one reading changes a failed camera calibration. Use **Map two readings** to explore the pair. Paste a spreadsheet with **Use my data**.

![A calibration that passes, needs another reading, or can be ruled out](docs/decision.svg)

Second Wind finds a range of readings that would rescue a fixed combination of estimates, checks the entire region for two readings, and can prove that **no cheaper single test or pair could establish a particular outcome**. It prepares a measurement request without giving away the targets, then checks the reply. A collaborator can verify the proof offline without rerunning the search.

**Try a real case.** The following command fetches seven pinned public archives and builds a private interactive replay. Open `.work/arrival/replay-2/Open replay.html`, reveal two measurements one at a time and check the frozen recipe on 1,775 other materials.

```sh
python3 -B -m lab.relive --download
```

In eight archived comparisons, two selected measurements reopened a study when no single reading could have done so. All eight checks held at the original decimal precision. Four recipes passed on other material IDs, and the incoming method alone passed in those four as well. A working combination on the first table is a reason to test it again.

[Use your own table](docs/measure.md) · [Check the mathematics](docs/decision-map.md) · [See all comparisons and misses](docs/measurement-results.md)

## Start locally

Use Python 3.11 or newer with SQLite and zlib. Run these commands from the extracted project directory. No account, model service or GPU is required.

```sh
python3 -B -m secondwind serve --port 0
```

Open the printed local address. On macOS you can also run **Open Second Wind.command**. It uses Swift and WebKit when available. For a single-file, offline reader of the examples, run `python3 -B -m lab.edition` and open `Second Wind.html`. The editable notebook, file monitoring and experimental retries require the running application.

**Try a decision that changes.** In Examples, open **Stellar diameters**. The optical experiment needs an array of telescopes and synchronized high-speed readout. Remove the readout evidence temporarily and inspect what stops working. Restore it, then try **Notebook → Plan measurements**. A hypothetical set of two readings on one shared module would open three testable routes.

**Bring a paper.** Switch to **My research** and import a searchable PDF, Markdown note or RIS reference. Choose **Evidence → Find unfinished work**. Review the proposed passage before turning it into a project. A paper can prompt a test. Only a checked, structured record can support a requirement. PDF extraction uses macOS Swift and PDFKit or an installed `pypdf`.

**Watch two failed changes work together.** In **My research → Retry lab**, try the simulated packet and save the failure. Enable the two local methods. Check the original bytes, both individual attempts and the joint result under Activity. The lab restores every input word. For real experimental outcomes, see **Combinations** and **Trial priorities → Forward replay**.

## Reopen a failed calibration

Three sensor estimates miss a shared tolerance. A fourth method misses it too. Can it change which mixtures are possible? This offline exercise generates the tables, runs two inbox checks, saves a proof and checks the resulting mixture on separate observations.

```sh
python3 -B -m lab.demo_partners
python3 -B -m secondwind --db .work/sensor-demo/notebook.sqlite3 since 3
```

The project moves from **failed** to **passed**. The constructed example needs all four methods. [Try your own estimates](docs/partners.md) or open **Estimates** in the notebook for real cases.

## A result you can check from the source data

In a French electricity forecast archive, no mixture of the first four methods met both error limits. A fifth forecast missed both limits on its own. Adding it made a four-method solution possible. A signed inequality rules out every triple even when its weights vary continuously.

[![Mean absolute error compared with two limits. All five individuals miss a limit. A blend of four passes both.](docs/four.svg)](docs/four.md)

The result holds for the specified 672 hours and collection of methods. Across five markets the replay found three such four-method cases. Only one of the three simple recipes passed the following 28 days. In a separate 65-block comparison, averaging all eight methods passed 58 times. The work demonstrates how to identify necessary components on recorded data. Prospective performance remains open.

```sh
python3 -B -m lab.verify_four --download
```

This independent check fetches two [pinned public forecast files](https://github.com/jeslago/epftoolbox/tree/47d6e0629f65ebd19d3c12cb5689dbad0c2ea078/forecasts) and verifies all 40 triple exclusions and three passing recipes at the original decimal precision. [Read the findings](docs/four.md) · [Inspect the proof](docs/library.md) · [Reproduce all five markets](REPRODUCE.md)

## What is different about this memory?

- A project remembers the deciding observation, uncertainty, units, operating conditions, prerequisites, exclusions and alternative solutions. Different devices cannot satisfy a same-device test by accident.
- New sources are matched by terms, possible mechanisms and earlier reviewed examples. The three lists remain separate because a held-out literature check found that combining them reduced recall.
- The planner supplies hypothetical values in a separate calculation to find the smallest missing measurements that could change a decision. It can compare a pair with either measurement alone.
- Evidence and decisions retain both effective date and arrival order. A correction can remove support even from a previously successful test. Reversing a withdrawal can restore it.
- Local tests cover fixed mixtures of estimates, lossless telemetry packets and transit windows in archived starlight. All other physical tests stay with the researcher. Imported articles cannot run code.

## What we measured

### A later study can reopen an old observation

A [2026 observing schedule](https://github.com/fran-zuch/ttv-prioritisation/tree/2c13053fb2f486f2268f1b3222816df0e764f583) changed two of nine screening decisions on the same Hipparcos observations. One change prompted a check of HAT-P-2 b. The [2018 reference](https://arxiv.org/pdf/1803.06187#page=2) and [earlier published epoch](https://academic.oup.com/view-large/20215996) differ by ten days despite identical printed periods and durations. The nearest predicted centers differ by 30.41 hours after accounting for whole cycles.

The [source investigation](docs/clock-audit.md) shows which observations change and how much timing error the conclusion tolerates. It cannot establish the inputs the authors actually used. The same screen flagged unrelated star and timing pairs. A flag needs inspection.

### Learning which failure deserves another test

For an engineering evaluation we imposed a 96-byte limit on packets derived from [public UCI measurements](https://doi.org/10.24432/C5RK5G). All 30 original recipes had failed. A case counted as needing both changes only after complete tests of either change alone and the combination, with exact decoding.

| Selection among 898 later failures | Trials | First repairs | Cases needing both changes |
|---|---:|---:|---:|
| Rank for a repair | 90 | 90 | 29 |
| Rank for a necessary combination | 90 | 85 | 80 |
| Nearest neighbors on just three features | 90 | 85 | 81 |
| Rank for combinations after 80 earlier selected trials | 90 | 90 | 89 |
| Three-feature neighbors with the same feedback, exploratory | 90 | 88 | 86 |

The initial tree failed to beat the simple neighbor method. At 180 review slots the updated model found 138 necessary combinations versus 139 before the update. Two external archives contained **zero** joint-only wins among 471 eligible inputs at native precision. A change of units can create or remove this opportunity.

The [full results](docs/results.md) include the failed hypotheses, experimental controls and time ordering. The [frontier review](docs/frontier.md) connects these mechanisms to prospective memory, continual learning, causal reasoning and scientific retrieval. General scientific discovery and benefit to independent research teams remain unproven.

## What ships

The repository includes source, six authored research examples, aggregate and per-case evaluation outputs, the [four runtime models](secondwind/data/models/), [14 study checkpoints](results/chronological/weights/) and their training code. The original weight files are available under [CC BY 4.0](secondwind/data/models/LICENSE.md). Third-party materials retain their own terms.

Raw sensor streams, telescope observations, source papers and private journals are excluded. The default sensor demonstration is generated locally. The [reproduction guide](REPRODUCE.md) covers the optional public data retrieval, controlled comparisons and tests.

The notebook stores data in `.state/` relative to the working directory. Back it up before changing versions. Personal notes stay local. Network feeds require an explicit choice, and running readers stop when closed. No background service is installed.
