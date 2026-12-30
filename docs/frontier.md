# What a failed experiment can remember

**New measured case.** A [signed error test](library.md) can reject future additions to a library without repeating a full search. A [five-market replay](four.md) found 36 such exclusions in one ordering and none in reverse. This limits the claim to a particular search and arrival pattern.

Suppose a laboratory shelves an instrument because its clocks drift. Five years later, a timing system for particle accelerators becomes available. A useful memory should do four things before it interrupts someone.

1. Find the old failure even though the new paper uses a different vocabulary.
2. Identify the measurement that would distinguish a genuine transfer from an appealing analogy.
3. Show the smallest compatible set of results that makes the old experiment worth repeating.
4. Keep the original failure and show what survives if the enabling result is withdrawn.

Second Wind is an implementation and a set of tests of that proposition. It gives priority to recorded measurements, keeps the retrieval models fallible and makes the decision reversible.

## Where prior work changes the design

| Research area | What is already established or proposed | Design consequence |
|---|---|---|
| Negative results | [Raccuglia et al.](https://pubmed.ncbi.nlm.nih.gov/27147027/) used unsuccessful material experiments as predictive evidence. [Negative Knowledge](https://arxiv.org/abs/2606.21024) turns research failures into typed observations that later agents can use. | Preserve the actual outcome, scope and a rival explanation. Separate the parts of an unsuccessful design that still worked. A failed overall design may supply a measured component for another. |
| Prospective memory | [PM-Bench](https://arxiv.org/abs/2607.12385) evaluates delayed intentions and environment changes. [Pro-Memory](https://arxiv.org/abs/2611.05731) separates retaining an intention from recognizing a useful occasion. | A project stays open after its first match. A new source, withdrawal or change of conditions can open or close a route. |
| Long-term memory | [StateGraph](https://arxiv.org/abs/2611.02912) tests dependencies under corrections. [Super-Mem, 21 December 2026](https://arxiv.org/abs/2612.34056), studies retaining associations when compressing a memory. [LongMemEval-V2](https://arxiv.org/abs/2605.12493) asks how experience affects later work. | Keep immutable source records and replay every support path at the selected date and arrival index. The historical view uses today's model for retrieval. |
| Continual learning | [Experience replay](https://arxiv.org/abs/1811.11682) addresses interference across tasks. [Interference and Retention](https://arxiv.org/abs/2607.09202) addresses how learning in a fixed representation can affect older tasks. | Keep the base vocabulary frozen and recalculate the contribution of active human labels. Corrections can be withdrawn. The small model updates immediately without writing users' evidence into its distributed weights. |
| Knowledge representation | [de Kleer's assumption-based truth maintenance system](https://www.sciencedirect.com/science/article/pii/0004370286900809) studies alternative supporting assumptions. [W3C PROV-O](https://www.w3.org/TR/prov-o/) distinguishes entities, activities and derivations. [MUSE](https://arxiv.org/abs/2608.10974) links problems, solutions and rationales in scientific text. | A candidate path contains evidence IDs and the individual claims they support. Prerequisites, exclusions, common-device requirements, measurement intervals and alternative routes constrain the search. The local event format is documented independently of PROV-O. |
| Cross-field discovery | [Latent materials knowledge](https://www.nature.com/articles/s41586-019-1335-8), [analogical search](https://arxiv.org/abs/2205.15476) and [SciMON](https://arxiv.org/abs/2305.14259) motivate retrieval beyond a shared topic. [MIR](https://aclanthology.org/2025.acl-long.1390/) studies methods as inspiration. [Cross-Pollination Retrieval](https://arxiv.org/abs/2610.25678) tests transfer across research fields. | Score a stated obstacle against possible remedies separately from literal similarity. Test both against a real citation corpus. The pooled score hurt retrieval here. The UI keeps the rankings separate. |
| Causal reasoning | [Bareinboim and Pearl](https://proceedings.mlr.press/v31/bareinboim13a.html) formalize conditions for combining results across populations. | Require compatible context and treat transport as a proposed test. A missing condition never counts as a measurement. Domain tags cannot establish causal identification. |
| Scientific evaluation | [FIRE-Bench](https://proceedings.mlr.press/v306/wang26d.html) evaluates recovery of earlier scientific results through executed work. [Sibyl-AutoResearch](https://arxiv.org/abs/2605.22343) studies an evolving experimental process. | Separate historical reconstruction from an experiment that actually runs on unseen inputs. Save negative replays and report the best simple comparator. |

Many recent sources above are preprints. They describe proposals or author-reported experiments. The cited work supports particular design choices, and no external paper validates this implementation.

## The research contribution to test

The unit of memory is a **decision that can change**. Two records can be topically distant yet decisive together. Conversely, a directly relevant paper can have no effect. The question is whether a particular set of claims changes the experimental options for a particular failure.

A project has an original observation, a proposed mechanism, a rival and a deciding test. Its conditions are alternatives, each of which may require several measurements at once. A method can require other methods. The search tracks the actual provider of every measurement. A provider cannot establish its own prerequisite, two incompatible devices cannot silently become one, and measurements from a different operating regime cannot fill a gap. Support for a candidate experiment and evidence that the combined experiment succeeded are recorded separately.

### Reason forward, ask backward

On a new input, the engine recomputes the applicable evidence graph. It recognizes a route only if each requirement has a grounded witness. It then looks for measurements missing from either the project or a supporting component. For each proposed set of one or two missing observations, it temporarily supplies exactly the boundary values in a separate graph and runs the same planner. Only a proposal that creates a complete route is returned. The virtual records are discarded. This identifies which observation to request next without treating its outcome as known.

For a high-is-good target, an interval passes when its entire range clears the lower bound. For a low-is-good target, its upper edge must fit. The limiting gap is expressed in the target unit. A 950–1,010 microsecond interval does not establish latency at most one millisecond. Two reports in the same named system and recorded conditions, one clearly passing and one clearly failing the same boundary, require adjudication.

**Scope.** This is a finite model of declared conditions. It can answer what follows from those conditions, including why a proposed combination is invalid. It cannot tell whether an unrecorded physical mechanism invalidates them. A new measurement may reveal a missing variable. That finding belongs in a new project revision. Inference about physical cause requires an appropriate experiment and expert interpretation.

### Learn which kind of success to look for

Each replay can produce two different lessons. The first is that the project now works. The second is that both changes were necessary within the tested family. A cheap successful fix and a previously invisible interaction deserve different rankings. The [allocation study](triage-plan.md) trains separate heads on the same failures. The labels come from every tested intervention on the same input, including unsuccessful interventions. This creates paired information that is unavailable from a success-only archive.

For each 128-word packet the engine can hold the data fixed and switch two changes on and off. If only the joint representation fits, then removing either change is sufficient to lose that fit in the measured search space. This statement is about the encoded bytes on that packet. It does not prove the interventions would be jointly necessary under another codec, another representation or another budget. Nor does it demonstrate that a new scientific theory is true.

### Why the engineering test is informative

[FLAC](https://www.rfc-editor.org/rfc/rfc9639.html) describes fixed prediction and Rice coding for audio. [Masui et al.](https://arxiv.org/abs/1503.00638) use bit transposition in a radio astronomy pipeline. [Sprintz](https://arxiv.org/abs/1808.02515) studies sensor streams. [Arrow](https://arrow.apache.org/docs/22.0/format/Columnar.html) and [TsFile](https://tsfile.apache.org/UserGuide/latest/FileFormat/Nulls.html) separate validity information from values. The benchmark draws from these established ideas. Its simple code is independent and does not implement the full named formats.

The test requires all four outcomes, an identical original input, all-in byte counts, a decoder, a second independently written decoder for the main example and a withdrawal that actually changes the notebook. The archive and operator choices were made by the developer. Once an operator is registered, the running application discovers which saved packets are eligible and performs the bounded tests itself.

## Historical checks

The following gates were authored retrospectively. They are demonstrations of faithful reasoning under a cutoff, with no claim that Second Wind predicted a published result.

### Stellar intensity interferometry

- A [2005 analysis](https://arxiv.org/abs/astro-ph/0507010) describes the earlier Narrabri measurements and the abandonment of the approach. It proposes reusing air Cherenkov arrays.
- [VERITAS in 2007](https://arxiv.org/abs/0709.3654) establishes four reflectors. [White Rabbit](https://proceedings.jacow.org/icalepcs2009/papers/tuc004.pdf) suggests a way to synchronize distant acquisition clocks. The latter is a lead until there is evidence on the array. The notebook uses year-end for a source with year-only precision.
- The [2019 instrument paper](https://arxiv.org/abs/1908.03095) reports 250 million samples per second and synchronization better than 100 picoseconds. This clears the example's 200 MS/s minimum and 200 ps maximum. The instrument is ready for a test. [An occultation measurement](https://arxiv.org/abs/1904.06324) has a similar end goal and a different method.
- The [2020 report](https://arxiv.org/abs/2007.10295) measures two stellar diameters to better than 5% precision. Replaying only the earlier evidence cannot produce that result.

### Quantum noise and solar modules

A [16 m cavity demonstration](https://arxiv.org/abs/2003.13443) reports 30 Hz quadrature rotation. The later [full-scale detector report](https://doi.org/10.1103/PhysRevX.13.041021) links frequency-dependent squeezing to reduction of both noise sources. The example records the installation and trial as two claims from one paper. They are not independent replications.

The photovoltaic example separates a [designated illuminated area in 2024](https://www.ise.fraunhofer.de/en/press-media/press-releases/2024/oxford-pv-and-fraunhofer-ise-develop-full-sized-tandem-pv-module-with-record-efficiency-of-25-percent.html), [cells in 2025](https://www.ise.fraunhofer.de/en/press-media/news/2025/scalable-path-to-produce-perovskite-silicon-tandem-solar-cells.html) and [a whole module in 2026](https://www.ise.fraunhofer.de/en/press-media/press-releases/2026/perovskite-silicon-solar-cells-meet-matrix-shingled-interconnection.html). A 1.92 square metre, 25.6% module clears two conditions. The notebook still needs the declared power retention on that same device. Its absence from this notebook says nothing about whether a qualifying result exists elsewhere.

## Search record and limits

A targeted search on 28 December 2026 used arXiv, publisher pages, ACL Anthology, PMLR, public technical standards, instrument reports and the linked dataset repositories. Search families included negative knowledge in automated research, prospective memory, dependency-aware revision, experience replay, cross-field transfer, methodology inspiration, scientific problem-solution graphs, causal transportability and rediscovery. Follow-up searches checked each historical instrument and measurement. Preference went to primary artifacts and author records with inspectable methods. Secondary summaries were used to locate sources. Searches were in English. This was not an exhaustive patent, product or research review. No priority claim follows from it.

### Reopening observations when a clock becomes available

The [Hipparcos recovery of HD 189733 b](https://arxiv.org/abs/astro-ph/0510286) and [McDonald & Kerins' comparison](https://arxiv.org/abs/1803.06187) supply a different test of prospective memory. A few faint points in an old instrument log can become interpretable once a completely separate observation supplies a usable timing reference. The missing information is a period, an epoch and a window width for the right target. The preserved data need no edits.

Second Wind uses these parameters as a typed input to a fixed measurement. It tests every interval of timing offsets with constant membership while retaining the sampling gaps. It also checks whether competing solutions for one named planet even predict overlapping windows at the earlier reference epoch. In the WASP-18 b example this exposed a sensitivity that a direct paper match would leave invisible. The [experiment](results.md) and [post-result follow-up](epoch-check.md) give the actual observations, controls and remaining uncertainties. A flag can never serve as a self-generated training endorsement.

An [additional source check](clock-audit.md) compared the published windows with a later schedule and two earlier primary tables. The same machinery must notice when a previously persuasive result becomes uncertain. An alternative timing never replaces the stored clock. Both the old and new trial remain visible. The program records only complete timing solutions and keeps mixed inputs in a separate diagnostic.

### What could reopen several projects at once?

An archive can also guide investment in measurements. Gather useful thresholds from open questions, normalize equivalent physical units and rerun every eligible project under each hypothetical reading and pair. A project can contribute to the pair-only count only if neither individual reading opened a route. This is a finite comparison over supplied candidate measurements. Equal numbers of readings need not mean equal cost. The [planner implementation](../secondwind/agenda.py) records which input each proposal used and what evidence is still required. The user must establish actual conditions and evaluate the outcome separately.

## Deciding before every measurement arrives

[Active testing](https://proceedings.mlr.press/v139/kossen21a.html) selects test labels to evaluate a model. [Active acquisition for optimization](https://proceedings.mlr.press/r16/zheng18a.html) studies the cost of reducing uncertainty about a linear program. Second Wind asks which measurements can decide a recorded failure after a new estimator appears. Separating inequalities rule out ranges of readings, while recipes at vertices cover a region of acceptable outcomes. A separate verifier reconstructs the boundary. [Mathematical construction](decision-map.md)

On the second materials comparison, a simple error-first order used twelve fewer readings in the missing condition. The system keeps the order advisory. A researcher can inspect a different case, compare every bounded pair within the size limit and test the saved recipe without fitting it again. [Experimental evidence](measurement-results.md)

## The prospective test still needed

Recruit laboratories willing to preserve real closed projects locally. Before exposure to new papers, agree on success criteria, conditions, excluded routes, privacy rules, allowable tests and a fixed budget for reviews. Freeze a dated copy of each record. Give blinded field experts equal-sized queues from keyword search, a strong semantic retriever and this system. Include plausible wrong-context matches and eligible negative reports. Record review minutes, missed opportunities, false reopenings, reproducible successful reruns per 100 reviews, time to discovery and what changes on withdrawal. Deduplicate by research family and source, preserve negative results and use a second laboratory for replication. Future success would be a larger number of independently reproduced outcomes at matched effort, with the original stopping reasons and mistakes still inspectable.
