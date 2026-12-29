# Open weights and their limits

The [reproduction guide](../REPRODUCE.md) identifies the inputs and intermediate files needed to repeat the analysis. Filenames in plain code refer to locally generated material.

The four [weight files](../secondwind/data/models/) are ordinary JSON. They can be read without executing a pickle, installing a machine learning package or calling a hosted model. The [license notice](../secondwind/data/models/LICENSE.md) applies to these original weights. Nothing in a private notebook is incorporated into the supplied artifacts.

| File | Input available at inference | Learns | Intended use |
|---|---|---|---|
| [bridges.json](../secondwind/data/models/bridges.json) | A note about a limitation and text from a possible remedy | Term specificity and context associations for 16 authored mechanism families | Propose papers, counterexamples and tests to inspect |
| [interaction.json](../secondwind/data/models/interaction.json) | Input descriptors and individual negative attempts | Residual error of adding single-method changes in encoded size | Rank 20 predictor and coder pairs in the original experiment |
| [signal.json](../secondwind/data/models/signal.json) | Fifteen summary features of the readings | Size in bytes of each of the same 20 pairs | Control in the first benchmark and selector after representation changes |
| [priorities.json](../secondwind/data/models/priorities.json) | Descriptors of an unresolved packet, missingness and original best byte count | Five separate outcomes, including first-choice recovery and a recovery requiring both changes | Order eligible cases for a limited number of new trials |

## Text model

The developer supplied two vocabularies per family, plus a discriminating measurement and rival in [roles.tsv](../inputs/roles.tsv). The training code scanned 1,431 publicly accessible arXiv metadata records from [a pinned mirror](https://github.com/jiyoung98/arXiv_metadata/tree/bb261cb3f67f04c1c893480842fffbdc6e28bcc5). It retained 949 engineering and learning contexts using the explicit category and title filters in [language.py](../lab/language.py). Its document-frequency table keeps 4,367 terms occurring in at least two contexts. The [aggregate counts](../inputs/vocabulary.json) allow offline fitting. See [arXiv metadata guidance](https://info.arxiv.org/help/oa/index.html).

Terms associated with a family receive prevalence-based weights. The two sides use different weights for symptoms and remedies. A role needs more than one lexical cue. This is a small English-language model with a developer-defined vocabulary. It will miss unfamiliar terms, confuse homonyms and sometimes suggest an irrelevant rival. Proposed tests are authored templates. A family match is neither a physical explanation nor a numeric claim.

Direct search uses length-normalized weighted terms. A second list proposes cross-field analogies using shared roles. Candidate paper mentions of numbers are presented as text to verify. They cannot satisfy a target. Only structured evidence can. User feedback adjusts scores for similar pairs. Each active vote contributes its sign multiplied by similarity to the current project and similarity to the candidate paper. The total is compressed to a bounded adjustment. Removing a record rebuilds this local correction from surviving evidence. It does not erase the archived source text.

The [MIR test](retrieval-plan.md) found a cost to mixing the two lists. On 139 test problems with 284 candidate papers, mean recall in five was 56.07% for literal similarity, 55.20% for BM25 and 43.17% for the experimental pooled score. The original display cutoff reduced visible recall to 25.07%. These figures are for the prespecified comparisons in [retrieval.json](../results/retrieval.json). The current interface separates direct and exploratory matches after seeing these results. Its combined workflow needs a new external evaluation.

### Learning and forgetting a connection

In the editable notebook a project can teach a later project through either a recorded review or a passing trial. For trials, the search must finish within its bounds, enumerate every passing route and find a source required on all of them. An alternative successful route can therefore remove automatic credit. The record of the old experiment stays intact. A paper recommendation cannot teach itself. A photometry flag is deliberately excluded from this teaching signal.

The transfer looks for two separate similarities. The current problem must resemble the earlier problem, and the candidate source must resemble the earlier useful source. Each review contributes the product of those similarities, with a negative sign for dismissal. The strongest supporting record and its receipts accompany a suggestion. The implementation uses a minimum similarity of 0.18 on each side, at least two common indexed terms for distinct records on each side and a signed total of 0.13. These are heuristic cutoffs. A problem and its proposed solution need not share any terms with **each other**.

A project’s own votes continue to influence its direct display. Other projects’ votes can contribute to **Learned connections**. They cannot reorder **Direct matches**. Withdrawing a teaching source or a vote rebuilds the association from the surviving records. This is reversible instance-based learning over the local archive. It does not update the public weights or remove text already present in an export.

The [feedback replay](experience-plan.md) simulated 108 earlier endorsements using development labels from the MIR dataset. Pooling votes directly into later rankings lowered recall in five from 56.07% to 48.49% in the original test set. Seven of 199 extra learned suggestions matched labels, compared with ten next direct results under the same reading budget. We changed the product to isolate direct rankings after seeing this. The [measurements](../results/experience.json) supply evidence against unrestricted transfer. They do not show that the separated feature improves overall scientific discovery.

## Retry models

A training case is a 128-word packet. The 20 outputs correspond to the product of five transforms and four coding methods stored in the JSON files. Each forest uses 20 trees, random feature subsets, 85% row samples without replacement and a maximum depth of eleven. A leaf is a vector of mean training values. The interaction model estimates a correction to the sum of each method's change relative to raw storage. The control predicts joint size directly. Both fit on 4,352 packets. The exact target and data boundaries appear in [the original plan](protocol.md).

The predictor-only methods retain a fixed word width. Their byte counts alone cannot distinguish them. The interaction model also sees residual distributions, so this comparison cannot isolate the causal value of remembering negative experiments. Its result fell behind signal-only on the primary endpoint. The demonstration retains the frozen comparison for inspection. The later recheck uses signal-only because of that finding. Neither model decides whether the output fits. Encoding and decoding the packet provide that evidence.

## Allocation model

The [allocation model](../secondwind/triage.py) learns from 501 unresolved packets with missing readings. It uses 32 multi-output randomized regression trees with a maximum depth of eight. Its 34 features describe the original payload, the earlier failure, missing positions, divisibility and signal variability. It never reads a site label, sensor type, date or updated encoded size at scoring time. One target concerns a single attempted repair and a different target requires all counterfactual trials in the new representation family. A positive joint label must fail under each intervention alone. The [allocation plan](triage-plan.md) specifies the conditional population and baseline rules.

Use the scores only for prioritizing this particular family of 96-byte packet tests. A score is an average of leaf frequencies and has no demonstrated probability calibration. The portable weights are not a general foundation model for science. No outcome from this software certifies a physical prototype.

## Time-ordered learning study

The [chronological plan](forward-plan.md) adds an initial allocation model trained on 414 earlier failures and thirteen refits. These are [open research checkpoints](../results/chronological/weights/), separate from the four weights shipped in the running application. They use the same input features and tree structure as the original allocation model. The [training implementation](../lab/forward.py) reads older outcomes, selects a limited feedback set, and then fits each policy using exactly those selected cases plus the original 414.

The initial model sees outcomes from the year starting in March 2014. Of 796 eligible distinct packets in the following year, each budgeted policy selects 80. The selection rules target probable repairs, probable joint-only success, uncertainty about joint-only success, or uncertainty about necessity conditioned on a joint fit. Eight uniform draws with fixed seeds provide an additional comparison. A larger-budget reference sees all 796 outcomes. Updates are full refits on retained cases. None runs automatically on private notes.

To see the difference between two uncertainty rules, suppose only both changes work in one quarter of the model’s estimated outcomes. If even the combination fails in the other three quarters, whether both are needed **given a fit** is already settled under these estimates. A different packet could have the same score for a joint-only success while easy fixes account for another quarter. Testing that packet could help distinguish necessity from a simpler repair. The conditional rule weights this ambiguity by the estimated chance of a joint fit. It relies on leaf frequencies, so this interpretation is approximate. The [plan](forward-plan.md) gives the exact scoring expression.

All ranking inputs are recorded in eligible.csv (`eligible.csv`), the scores (`scores.csv`) and the [source packet arrays](../inputs/years.json). The [frozen manifest](../results/chronological/frozen.json) commits the selected cases, inputs and weights. The [later-year evaluator](../lab/next_year.py) checks them before decoding new representations. The [audit](../lab/forward_audit.py) independently reconstructs cohort membership, exclusions, feedback budgets, training label counts, ordering and the later evaluation. [JavaScript](../tests/chronology.cjs) checks the model predictions directly from raw packet bytes.

In the [time-ordered comparison](results.md#learning-from-earlier-experiments), the initial forest identified 80 of the 157 joint-only cases in its first 90 slots. The three-feature neighbor rule found 81. Updating from 80 earlier likely interactions found 89, compared with 83 for the proposed conditional rule. Its comparison against the random mean of 83.75 failed. The [neighbor refits](../lab/feedback_control.py) and the [updated repair ordering](../lab/matched.py) were exploratory after the main result. They leave the published weights unchanged.

## Rebuild

Run the commands in [the reproduction guide](../REPRODUCE.md) in a fresh copy. Each training process writes its own JSON. The reference measurements use Python 3.14 and zlib 1.2.12. Other compression builds can produce different bytes and may change the fitted targets. Retraining does not require MIR data. The MIR citation rows were used only in an external evaluation.
