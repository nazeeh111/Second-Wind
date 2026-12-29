# A failure that can test a future method

The design question is what to save when a project runs out of options. Saving just the best error and its threshold discards the direction of each mistake. Second Wind retains a short recipe for reconstructing a stricter test on the original rows. It can apply that same test to a new method, including one from a different discipline, as long as the output estimates the same quantity.

## One group at a time

For each row, subtract the observed value from the estimate. The result is its **residual**. A positive residual overshoots and a negative residual falls short. In each group sum their absolute values. The group passes if that total is no larger than its allowance.

A **fixed convex mixture** assigns one nonnegative share to each method. All shares sum to one and stay constant across rows and groups. Its residual in a row is the same weighted average of the separate residuals. We allow zero shares, so every smaller subset is already included.

Take the signs of the residuals from any failed attempt. Set a sign to zero when the residual is zero. Multiply each alternative's residuals by those signs on the corresponding rows. Their signed sum is at most their absolute sum. Consequently a passing method must obey this signed test too. Its value for a mixture is the weighted average of the individual test values.

For example, imagine the only two estimates for a row overshoot by 3 and 5, with allowance 2. Choose a positive sign. Every blend overshoots by at least 3. A new estimate that overshoots by 4 can be ruled out at once. A new estimate that undershoots by 1 deserves a test. Its share must be at least one quarter, because reducing the best earlier excess of 1 with its spare allowance of 3 requires at least that much. Other rows can impose stricter requirements.

## Two methods

Let `w` denote the share of the first method. Each signed test puts an upper or lower bound on `w` or rules out the whole pair. Intersect these bounds with the closed interval from zero to one. Try both endpoints of the remaining interval. When an endpoint fails, the signs at that endpoint provide a new test which removes it. A finite table has finitely many sign patterns, so the process terminates.

If both endpoints pass, every point in between passes by convexity of absolute value. The interval is complete because the solver only removed weights that necessarily failed. When the constraints conflict, either one test excludes both endpoints of the original interval or two bounds cross. The rejection therefore takes at most two signed tests to explain. The [Python solver](../secondwind/partners.py) reuses new tests on subsequent pairs. The [browser solver](../secondwind/static/partners.js) independently sorts all sign changes and checks the linear pieces.

## Any number of methods

The same reasoning allows us to add signed tests with nonnegative multipliers. Subtract the corresponding error allowances from the signed sums first. For method `j` define its score `q(j)` as the resulting weighted sum. Every passing mixture must have a nonpositive average score.

If all the scores are strictly positive, all mixtures fail. Divide the smallest score by the sum of each multiplier times the size of its group. The result is a lower bound on the mean error **above** the allowance in the worst group. To see this, replace every signed sum by its absolute sum. This increases or preserves the score. The normalized result is a weighted average of group mean errors above their allowances and cannot exceed the maximum.

To test future arrivals, let `p` be the smallest old score and `r` the smallest new score using this **unchanged** test.

- If `r` is strictly positive, the earlier proof still excludes every mixture.
- Otherwise, the combined share `t` assigned to new methods must satisfy `(1 − t)p + tr ≤ 0`, which implies `t ≥ p / (p − r)`. When `r` is zero, the new methods must carry all the weight.
- A method can escape this single rejection and still fail. Run the full test again before reporting a solution.

The [search](../secondwind/library.py) alternates between a finite matrix game and measuring the proposed mixture. Rows are signed lower bounds divided by the corresponding group size, scaled to a common integer denominator. Columns are methods. Each failed proposal supplies another row. The solver checks the actual candidate's absolute loss or the strict positivity of a signed proof before returning. An exhausted search stays undecided.

## How to prove a minimum

When a subset fails, score **all** available methods using its rejection. Every set capable of passing must contain at least one method with a nonpositive score. The [minimum search](../secondwind/minimum.py) remembers those lists. It tries subsets from small to large, skipping any that miss an entire list. Thus an experiment on two methods may rule out many untried teams of three or more.

The checker first recomputes all tests from signed residuals. If a passing mixture uses four members, the checker must cover every three-member subset with a rejection. Every pair or singleton is contained in some triple and inherits its rejection. This establishes minimality independent of the search order. When one signed test excludes the complete collection, it is sufficient by itself.

## Scope and research lineage

The mathematics uses established convexity, separating inequalities, matrix games and incremental constraint generation. [Benders' partitioning work](https://doi.org/10.1007/BF01386316) is an early example of generating constraints when needed. [Robust forecast combination](https://www.sciencedirect.com/science/article/pii/S0169207019300615) and [the difficulty of beating simple averaging](https://econweb.ucsd.edu/~gelliott/Combination.pdf) also predate this project.

The research contribution under test is the notebook behavior. Retain an executable mathematical consequence of failure, verify it against the next method on the same rows, infer the minimum contribution the newcomer would need and find a smallest combination when it changes the outcome. Whether this leads to useful discoveries in independent laboratories remains open. The method does not establish causal compatibility, extrapolate to new operating conditions or prove impossibility for adaptive, nonlinear or physically different designs.

The [whole-library protocol](library-plan.md) and [minimum-size protocol](minimal-plan.md) report how this was tested. [Run the checker](four.md) without the optimizer.
