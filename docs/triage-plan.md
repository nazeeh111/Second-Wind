# Predict which failures are worth revisiting

28 December 2026. New decision task designed after the first retry evaluation and the follow-up development counts. The follow-up runner is computing confirmation packets, but the confirmation aggregates and outcomes have not been inspected for this analysis. The new training code will consume development data only. These are local, dated commitments, not an external preregistration.

## Decision

Suppose the archive contains more failures than can be rerun. When two techniques become available, choose the first 10% of open cases to recheck. Is the same set of cases best for finding a working repair and for learning a new interaction?

The source examples are the four sites from March 2016 which became development data in the follow-up. The test examples are the first eight sites from March 2015. The blocks do not overlap in site or period. This is a data transfer test in **reverse calendar order**. It says nothing about prospective forecasting. The dates refer to the sensor data, not the age of the compression techniques.

## Boundary

Consider only a 128-word packet with at least one missing observation that no original single or paired method fits in 96 bytes. The original failed sizes and word values are available, plus the specifications of the new methods. Exclude site, date, channel and new encoded sizes from input. Remove exact duplicate word sequences across the split from test. Also report the count of repeated sequences within test. Break ties deterministically by the digest of the original 128 words.

1. **Repair queue.** A win is a fit on the first attempt with both representation changes and the frozen signal selector. The target is the always column in the follow-up. The test cost is one full updated trial per selected case.
2. **Interaction queue.** A win requires evidence that only the combined representation can fit, after checking all 20 predictor and coder combinations for each arm. This is the joint_only endpoint in the follow-up. The test cost is a full factorial audit per selected case. A prediction is never counted unless the audit confirms it.

Train a multi-output ensemble of 32 randomized regression trees to predict the two outcomes and the three individual and joint feasibility indicators, from a development-only archive of failed traces. Use the fraction of positive labels at the selected leaves, averaged across trees. Report this as a prioritization score. It is not a calibrated probability.

Compare both learned orderings on both endpoints. Also score uniform random choice in expectation, the smallest original miss, a simple rule prioritizing the number of removable bits from exact scale before the smallest miss, and the frozen signal-size model applied to both transformed readings without encoding them. For specificity, include a non-trained rule ranking the predicted minimum under the joint arm against the better of the single arms. Prefer cases predicted to cross the cutoff only jointly. The rule's score is the smaller of the predicted joint headroom and the best single-arm shortfall in bytes.

## Reporting

The primary budget is ceil(10% of eligible test cases). Show 5%, 20% and 50% in addition. Report integer hits and selection precision for each queue, false starts, total possible hits, top-budget overlap and the effect of testing within each site separately. Count each distinct reading sequence once as a sensitivity check. No packet-level significance test. A result supports using the interaction ranking only if it beats both the repair ranking and the best declared non-trained or frozen priority on its own primary endpoint. Report any result that does not clear this test. This is an exercise in allocation under an imposed cost constraint. Enumerating every combination remains practical for these particular software packets.
