# When can a new method change an impossibility result?

This diagnostic was designed after the paired replay. The average of eight methods had passed more blocks than the selected pairs. That fact motivated a different question. Is an archived failure actually unavoidable for every fixed convex combination of the methods at hand? Which changes deserve a fresh search?

Use all five [public archives](partners-inputs.json), the same units and rounding and the same two group constraints as [the earlier comparison](partners-plan.md). Split each 728-day file into 26 non-overlapping blocks of 28 days starting at day zero. Use the simultaneous outcomes on each block as a fixed laboratory test. These records have been used in the earlier study. No new forecast accuracy is being estimated here.

1. Admit eight individual forecasts in archive column order. At each prefix of two to seven methods, find a feasible fixed nonnegative mixture summing to one or a proof that none can meet both error limits. Stop on undecided cases and count them separately. A single passing method or equal mixture is sufficient to prove feasibility.
2. If the library is blocked, record the proof before inspecting the next method. Check its signed error in that one test. Count how often that test alone proves continued failure and how often a new search is necessary. Independently solve the expanded library even after a rejection. Check every old infeasibility certificate and new feasible mixture directly on the original errors.
3. Count transitions to feasible with an individually unsuccessful entrant, distinguishing those where no pair in the expanded library works. Screen every pair where needed. Report all five markets and distinguish mixtures that use at least three methods from cases where three are **necessary**. An inability to produce a proof is not evidence of impossibility.
4. Repeat in reverse column order as a sensitivity check. The archive order models arrival, not actual invention time. The blocks are repeated across the two orderings. Never pool them as independent evidence.

A single contradictory example invalidates the early exclusion rule. The diagnostic can assess the exactness and utility of this form of memory on these stored forecasts. Further evaluation would be needed on different benchmarks and in actual research practice.
