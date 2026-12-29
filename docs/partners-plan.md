# Can two rejected predictors pass a test together?

## Decision fixed before scoring

A scientist has several estimates of the same quantity. Could a new, individually disappointing estimate make a previously rejected one useful? The experiment concerns forecast errors on archived observations. It has no trading objective.

Use the [published predictions](https://github.com/jeslago/epftoolbox/tree/47d6e0629f65ebd19d3c12cb5689dbad0c2ea078/forecasts) accompanying [Lago et al.](https://doi.org/10.1016/j.apenergy.2021.116983). Check sizes and Git objects against [the input list](partners-inputs.json). The experiment uses all five files, each with 728 consecutive 24-hour days. Before the plan was saved, files were obtained and the headers, spans, row counts and first example in BE were inspected. No errors or outcomes were scored. This is a local record of a retrospective design, with no external time seal.

## Rules

- Preserve file order. Verify each hour. Round every decimal in each file independently to the nearest millionth, with ties to even. Use integer absolute errors and rational weights. Each method must have a finite output on every row. Stop and document any exception.
- Use the four DNN and four LEAR individuals, in file order. Consider all 28 distinct pairs. Each prediction is a constant fraction of the first member plus the remaining fraction of the second, with fractions between zero and one inclusive. No refitting of the original forecasts.
- Require mean absolute error no larger than the published **LEAR Ensemble** separately in the first twelve and last twelve hours of the day, in the clock supplied by the archive. This is a relative performance test. A candidate fails if it exceeds the reference in either half. This criterion is ours. The authors did not label these methods failures.
- Primary trials start on zero-based days 364, 392, …, 700. In each market, use only the 84 immediately preceding days for discovery. Then test on the next 28 days. Those 13 outcome blocks never overlap within a market. Later decisions may use previously revealed outcomes. This does not imply independence.
- Consider only pairs whose two members both fail on the earlier interval. Intersect the **complete** sets of passing weights over the two groups. Choose the pair with the widest nonempty intersection. Pick its midpoint. Break all ties by original column order. With no such pair, abstain. Never tune the weight on the outcome block.
- Count a confirmed recovery only when the selected blend passes and both components still fail on the later block. Count every abstention in the 65-trial denominator. Also report ordinary passes, both-component failures and the results for each market. Count blocks with no qualifying single across the full library separately.
- Primary comparison uses a half-and-half blend, chosen on the same earlier pool of failed pairs to minimize the worse of the two group error ratios to the reference. Require that both groups pass on the earlier window or abstain. Report both directions of discordance, not just the difference. Claim no advantage in recovery count unless the widest-interval rule has a strictly larger count.
- Additional controls use the equal blend of the selected pair, the best individual in earlier worst ratio, all eight equally weighted, and the published DNN ensemble. Report pass counts on later data. The latter three controls cannot earn a two-component recovery. For a target of zero, zero error earns ratio one and positive error ranks worse than any finite ratio.
- As a longer stress test, repeat once in each market using days 0–363 to select and days 364–727 to test. Keep these five comparisons separate. Do not pool results across price units.

## Learning and audit

The product should remember a failed test as a constraint on a future partner. A signed vector of residual directions from any earlier attempt gives a lower bound on the error of every candidate on the **same** rows. Keep the row identities, reference and group definitions fixed. Reject a pair early only with a contradictory pair of bounds or a single impossible bound. Count how many pairs are ruled out using stored information and check that this never discards a feasible pair. Recheck each emitted interval or rejection with a separately implemented verifier. Distinguish finding a mixture on recorded data from substantiating it on later observations.

The primary comparison is descriptive and has no significance threshold. It would take additional independent sites, new observation streams and prospective use to establish generalization. There is no claim that convex forecast combination, sign inequalities or interval intersection is new.
