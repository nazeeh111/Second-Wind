# The geometry of a decision before measurement

**Question.** An old library of methods failed. A colleague has another method with a few measured outputs, a few rough intervals and some completely unknown outputs. Can we tell them which tests could change the conclusion? Can they check the answer without trusting our optimizer?

This note covers scalar estimates of the same quantity on the same cases. It does not apply to arbitrary physical designs or give a probability of discovery. [Open the worked example](../Start.html) · [Run the experiments](measurement-results.md)

## One set of weights for every case

Write the earlier signed errors in row $i$ as the vector $a_i$. The incoming signed error lies between $l_i$ and $h_i$. The researcher supplies bounds on the readings. We subtract the observed value from both ends. A mixture has earlier weights $u$ and incoming weight $t$. They are nonnegative and sum to one. The same mixture applies to all rows in every group.

For fixed weights, put $z_i=a_i^\top u$. The optimistic and adverse absolute errors are

$$
L_i=\max(0, z_i+t l_i,-z_i-t h_i)
\qquad
H_i=\max(0, z_i+t h_i,-z_i-t l_i).
$$

The first is the distance of the residual interval from zero. The second is its largest absolute endpoint. A group with budget $B$ requires the sum of its errors to be at most $B$. A reference column sets $B$ to the sum of its own absolute errors in that group.

First check the earlier methods alone on all rows. If they fail, test the optimistic sums. Failure there rules out every completion. A pass at the adverse sums gives **one fixed recipe for every remaining completion**. Rows are allowed to vary independently. A pass at the optimistic check and failure at the adverse check leaves the question open. The order of the two quantifiers matters. A separate recipe for every completion may exist even when no single recipe works uniformly.

A question mark has no finite bound. Set its optimistic loss to zero, even at $t=0$. This is a relaxation. In particular, an old-only mixture can pass that relaxation after some rows have been dropped. It does not establish attainability. After ruling out the old library, any robust recipe would require $t>0$, so one entirely unbounded row prevents a uniform pass.

## A proof that all mixtures miss

Each loss is a maximum of affine functions. On a trial mixture, select its maximizing sign in every row of a violated group. The group sum for those signs is a lower bound on its true loss, linear in weights. Subtract the allowed sum from each method's coefficient since the weights sum to one. Every feasible mixture must put the resulting linear form at or below zero.

Keep the violated inequalities and solve a finite matrix game. One player proposes the mixture. The other assigns nonnegative mass to signed group tests. A strictly positive weighted score on **every method column** excludes any blend. The verifier evaluates only the selected signs, masses and budgets. It checks every original row independently for a positive result. Fixed integer scaling, fraction-free pivots and comparison by cross multiplication avoid a feasibility tolerance. Solver limits are explicit.

Suppose a separating test assigns mass $m_j$ to group $g_j$ and the minimum column score is $s>0$. At least one group's mean error exceeds its own mean limit by at least

$$
\frac{s}{\sum_j m_j |g_j|}.
$$

Indeed, if every group had a smaller excess, the weighted test could not reach $s$. The quotient need not be the best lower bound. The CLI reports it as a fraction in the observation units.

## All values of the next reading

Choose a case and replace its incoming reading by an exact variable $x$. A failed probe produces a fixed vector of signed tests. Only the incoming column can change with $x$, and its new score is affine, $a x + c$. Every old column remains strictly positive. Thus the entire half-line $a x + c > 0$ is impossible for the current check. When $a=0$ a single inequality can exclude the whole axis. The solver keeps the tightest bounds in each direction and rounds **inward** to the millionth grid. A feasible probe can also certify an entire subinterval from spare group budget.

To see why endpoint recipes cover the interval between them, take feasible recipes $w_L$ and $w_H$ with respective incoming shares $t_L$ and $t_H$. At $L \le x \le H$, normalize the following vector to total mass one.

$$
(H-x)t_H w_L + (x-L)t_L w_H.
$$

The incoming prediction term then equals the same combination of the two endpoint contributions. All other terms are convex or linear in the weights. Every group still passes. A feasible endpoint with zero incoming share already works across the axis for that check. When the endpoints coincide, use the point recipe. The certificate needs at most two supporting exclusions and the endpoint recipes for each of the two ranges.

## Two readings at once

![The joint feasible polygon and two cross sections](decision.svg)

In the example the exact feasible set on the rectangle is described by two shared inequalities,

$$
x+5y \ge 94,\qquad x+y \le 62.
$$

Here $x$ is the warm reading and $y$ the cold reading. The four vertices are $(39,11)$, $(51,11)$, $(49,13)$ and $(29,13)$. The vertical slice at 50 stops at 12. The horizontal slices at 11 and 13 differ. The intersection of all horizontal slices is 39 through 49. In this particular example those values also admit one blend robust to every cold reading. The proof of a robust interval in general must use the adverse test directly.

**Construction.** Start with the supplied rectangle for two readings of the *same* new method. At a corner either a passing weight vector is found, or a strictly separating test is found. The old columns do not depend on the two readings. Therefore the new column must satisfy a half-plane constraint. Clip with this inequality and repeat, preserving surviving corner witnesses. Do this separately for optimistic and adverse losses on the remaining rows.

A difficulty is that strict separators can approach a true edge indefinitely. Our implementation retains the strict witness and solves a small second linear program on its active signs. Hold the total mass at one, require each old score to be nonnegative, and maximize the incoming score at the rejected point. The strict witness already excludes zero incoming weight throughout the rectangle for these signs. Therefore a positive incoming score with nonnegative old scores also excludes the point. This second test is allowed to touch zero on old columns. That lets it meet an exact supporting line. The search can still abstain after 64 cuts per region.

**Coverage.** Any convex combination of feasible vertices is feasible. Divide each vertex recipe by its incoming share, combine the resulting vectors with the desired barycentric coefficients and renormalize. This works because each rescaled recipe has unit incoming share. If a vertex has zero incoming share, that recipe suffices throughout the rectangle for that check. The browser recovers exact shares inside a guaranteed triangle and rechecks them against all remaining intervals. It handles segments and points separately.

**Independent verification.** The checkers intersect every pair of supporting lines, including the four sides of the rectangle. They discard intersections outside any half-plane and require a passing witness for exactly the remaining vertices in cyclic order. A nonempty bounded polygon, segment or singleton always has a vertex. No vertices proves emptiness. Each position is stored as three decimal integer strings $[p,q,d]$ meaning $(p/d,q/d)$ in millionths with $d>0$. This preserves rational vertices between display ticks. A shape of positive real area need not contain a measurement-grid point. The reported area is a geometric fraction, never a success probability.

## How much has to be measured?

The one-step screen gives inexpensive **lower bounds** on effort. To pass robustly, a worst-case rejection must stop excluding the incoming column. For a row of width $h-l$ with total positive and negative sign masses $P,N$, revealing it can reduce the score by at most $(h-l)\max(P,N)$. Sort these gains to bound the number of readings needed. Fill the required gain fractionally by gain per unit cost and round the resulting cost up. The sum of the cheapest necessary number of eligible readings is a second cost bound. For rejection, at least one group must lose the slack of a currently feasible optimistic blend. The same gain calculation with its per-row adverse-minus-optimistic losses gives a lower bound. [Implementation](../secondwind/purchases.py)

The **cost search** solves a different problem. Among requests of one or two bounded readings, what is the least total cost at which *some* outcome could establish a pass? At which cost could an outcome rule out the library? The two minima may disagree.

- For a pass, use optimistic losses on the selected rows and adverse losses elsewhere. For a feasible mixture, choose selected readings closest to cancelling its residuals and verify the resulting exact grid point with the adverse test. Rounding can fail. In that case we retain any lower bound and refrain from treating the failure as an exclusion.
- For a rejection, test the corners of the requested box with all other values optimistic. A single failed corner suffices. Passing recipes at all corners cover every intermediate combination by the same perspective argument. A pass using a relaxed unknown remains only a pass for that relaxation.
- A stored failure can exclude many other sets by the sign-mass calculation. A stored optimistic recipe and its group slack can also cover many other corners. The verifier examines **every cheaper choice** with these witnesses. It recomputes the price directly from the table. If the proof has a gap, the output is a candidate or an incomplete result. Missing proof entries cannot preserve a minimum by assertion.

## What learns and what stays fixed

With no interval, the suggestion model predicts each new output from earlier methods. Each prior method receives weight inversely proportional to its cumulative absolute disagreement with the already revealed new values plus a stabilizer. The stabilizer is one tick plus the lower median of the disagreement totals. A bounded interval instead uses its midpoint for ranking. At each round the model recomputes these weights.

If the projected library fails, the order seeks readings that advance one signed exclusion per unit of cost. If the projected mixture could pass, it seeks reductions in the largest group shortfalls. A fallback uses prior errors relative to group budget and price. These are inexpensive heuristics. Another order can be better. The original measurements and bounds alone determine the decision.

The scope differs from [active testing](https://proceedings.mlr.press/v139/kossen21a.html), which selects labels to estimate model performance, and [active information acquisition for linear optimization](https://proceedings.mlr.press/r16/zheng18a.html), which studies noisy samples of unknown parameters. Here the targets are known. The unavailable quantities are estimates from one incoming method. The application asks whether a specific, finite set of limits can be certified under supplied bounds. Convexity, linear optimization, matrix games and half-plane clipping are established techniques. This project tests a particular composition of them. It makes no claim of priority.

[Independent screen arithmetic](../secondwind/screenproof.py) · [Joint boundary checks](../secondwind/regionproof.py) · [Cost checks](../secondwind/designproof.py) · [Browser checker](../secondwind/static/verify.js) · [Results](measurement-results.md)
