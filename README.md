# Second Wind

**Keep the reason you stopped. Find out when it changes.**

A local research notebook for failed experiments, abandoned designs and unanswered questions. A researcher records the observation that stopped a project, competing explanations and the conditions that would justify a retry. When new work arrives, Second Wind checks what changed, which sources matter and what still needs measuring.

[Ten-page research report](output/pdf/Second-Wind.pdf) · [Use your own data](docs/use.md) · [Experiments](docs/results.md) · [Model cards](docs/models.md) · [Reproduce](REPRODUCE.md)

## Start locally

The application needs Python 3.11 or newer with SQLite and zlib. No account, model service or GPU is required.

```sh
python3 -B -m secondwind serve --port 0
```

Open the printed local address. On macOS you can also run **Open Second Wind.command**. It uses Swift and WebKit when available. For a single-file, offline reader of the examples, run `python3 -B -m lab.edition` and open `Second Wind.html`. The editable notebook, file monitoring and experimental retries require the running application.

**Try a decision that changes.** In Examples, open **Stellar diameters**. The optical experiment needs an array of telescopes and synchronized high-speed readout. Remove the readout evidence temporarily and inspect what stops working. Restore it, then try **Notebook → Plan measurements**. A hypothetical set of two readings on one shared module would open three testable routes.

**Bring a paper.** Switch to **My research** and import a searchable PDF, Markdown note or RIS reference. Choose **Evidence → Find unfinished work**. Review the proposed passage before turning it into a project. A paper can prompt a test. Only a checked, structured record can support a requirement. PDF extraction uses macOS Swift and PDFKit or an installed `pypdf`.

**Watch two failed changes work together.** In **My research → Retry lab**, try the simulated packet and save the failure. Enable the two local methods. Check the original bytes, both individual attempts and the joint result under Activity. The lab restores every input word. For real experimental outcomes, see **Combinations** and **Trial priorities → Forward replay**.

## What is different about this memory?

- A project remembers the deciding observation, uncertainty, units, operating conditions, prerequisites, exclusions and alternative solutions. Different devices cannot satisfy a same-device test by accident.
- New sources are matched by terms, possible mechanisms and earlier reviewed examples. The three lists remain separate because a held-out literature check found that combining them reduced recall.
- The planner supplies hypothetical values in a separate calculation to find the smallest missing measurements that could change a decision. It can compare a pair with either measurement alone.
- Evidence and decisions retain both effective date and arrival order. A correction can remove support even from a previously successful test. Reversing a withdrawal can restore it.
- Two bounded adapters can perform real local checks, covering lossless telemetry packets and transit windows in archived starlight. All other physical tests stay with the researcher. Imported articles cannot run code.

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
