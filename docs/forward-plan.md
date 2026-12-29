# Learning from the experiments the lab can afford

29 December 2026 UTC. Local analysis commitment. This follow-up addresses the reverse calendar split of the earlier [allocation comparison](triage-plan.md). The mechanism, decision task, earlier simulation results and all feedback-year labels are known. The 2014 source and 2016 evaluation station-years below have not been scored for compression or prioritization. The original CSVs were downloaded and their structure inspected in the earlier work. No external, blinded or prospective collection is claimed.

## Ordered cohorts

Keep the same [packet definition and byte rules](protocol.md), eight channels and 68 disjoint packets of 128 words per station-channel. Time refers to the original measurements. Interventions are software replays on those words. Each annual period begins on 1 March. The first eight and last four names refer to the fixed order in [prepare.py](../lab/prepare.py).

| Start | Stations | Purpose |
|---|---|---|
| 2013 | First eight | Keep the original, frozen signal-only pair selector. |
| 2014 | Last four | Learn a new set of priority weights from measured failures. |
| 2015 | First eight | Simulate a budgeted round of feedback using earlier recorded outcomes. |
| 2016 | First eight | Freeze all scores and rankings before measuring any updated representation. |

Only evaluate packets containing at least one missing value for which all 30 old methods exceed 96 bytes. Retain one instance per exact 128-word sequence within each cohort, in original file order. Exclude repeats of any earlier cohort, including the original signal training packets. Also exclude from final evaluation any input identical to a previously examined four-site test packet, even though that test file is not used for training this study. Report exclusion counts. Site, channel and block identifiers serve joins and reporting only.

This split puts all fitted labels earlier than final measurements. The initial priority model transfers to other sites. The signal selector and the feedback round reuse the evaluation sites at earlier dates. The design itself has already seen results from four other sites during the same weather year. This is a forward-time replay on previously unscored station-years. The concept and evaluation have not been isolated from all information about that region or year.

## Endpoints and first comparison

A **repair** fits on one trial after applying both representation changes with the frozen signal-only selector. A **joint-only** case fits with both changes under exhaustive pairing and cannot fit with either change separately under any of the 20 pairs. For a joint-only answer, every selected experiment gets a complete four-condition check. We impose equal numbers of cases. These evaluations have different computational costs.

Train the same 32-tree depth-eight regression ensemble with the same features, five outcomes, sampling fraction and seed 5409 as [the existing model](../lab/triage.py). Learn from 2014 only. Rank 2016 by its repair and joint-only outputs separately. Include the following controls fitted only on the source cohort.

- Nine nearest neighbors on all 34 standardized features and on old minimum, gap count and common divisor only. Use population standard deviations, treating a constant column as scale one. Break distance ties by source order.
- Smallest original miss, largest exact divisor first with smaller miss as second key, and the frozen signal model's joint headroom score from the original allocation plan.
- Uniform selection in expectation, using all eligible target outcomes. Do not change the population to exclude inputs with no removable scale.

The primary endpoint is the number of joint-only cases in the top 10%, rounding up. Count first repairs on each same list and the overlap of the two main lists. Report 5%, 20% and 50% as well as per-station 10% lists. Rank ties by digest of the original words. An advantage over a repair objective requires a strictly greater count. A claim for the tree over simpler choice rules additionally requires beating both neighbor rules and every fixed rule. Retain any reversal, tie or failure.

## Learning after a limited feedback round

The initial model can ask which earlier failures deserve a full comparison. Each policy receives a hypothetical review budget of 10% of eligible 2015 cases rounded up, with no access to 2015 outcomes for selection. The same archive is replayed for each policy. The only labels added to the 2014 training data are those the policy selects. Preserve original archive order within the added subset. Refit each model from scratch with the original seed and hyperparameters. Record the 2015 benefit and the 2016 ranking from the joint-only output of each refit.

We test a choice rule intended to distinguish learning why a repair worked from obtaining a repair. Let `p` be the ensemble score that only both changes suffice and `q` its score that some joint configuration fits. Joint necessity implies joint feasibility, so `0 ≤ p ≤ q`. Score the experiment by `4p(q − p) / q` when `q` is positive, or zero otherwise. This equals the estimated feasibility multiplied by the binary variance of necessity conditional on feasibility, scaled to a maximum of one. It favors cases where a fit is plausible but the contribution of both changes remains uncertain. These leaf frequencies are heuristic scores with no calibration guarantee.

Compare this policy with taking the highest initial repair score, taking the highest joint-only score, unconditioned uncertainty `4p(1 − p)`, and eight equally sized uniform samples without replacement from Python random seeds 100 through 107. Report each random draw, their average and their range. Also report the unchanged model and a refit with every 2015 label. The latter uses a larger budget and need not be an upper bound. A positive claim about the conditional rule requires beating the unchanged model, both greedy rules, unconditioned uncertainty and the mean random result on the final 10% count. Do not tune on final results.

Save the learned JSON models, ordered candidate inputs, feedback selections and final score table first. Pin these with the code before deriving the final four-condition sizes. Retain per-case outcomes separately. No packet-level confidence intervals or population significance tests. A good chronological result would still need a prospective trial in another laboratory.
