# A test triggered by Second Wind's own failures

28 December 2026. This follow-up was designed after the 96-byte results. It is exploratory on the original four test stations. The confirmation split below has not been scored. The plan uses existing public data and is not an external preregistration.

## Why revisit

Of 502 stranded packets containing at least one missing observation, only one met the budget with any of the original 20 combinations. Nearly all the failed packets with missing data came from particulate or carbon monoxide channels. Many raw readings are also likely to land on a coarser grid than the device format allows. Missingness, coarse resolution and inherently more variable sources are competing explanations. A subgroup association does not establish which matters.

## Two small transfers

1. Borrow the separation of value and validity used in [Apache Arrow](https://arrow.apache.org/docs/22.0/format/Columnar.html) and [TsFile](https://tsfile.apache.org/UserGuide/latest/FileFormat/Nulls.html). Record missing positions. Carry the last value forward only inside the compressor. Use the first valid value for a leading gap or zero if no value is available. Restore every missing marker during decoding. Store the shorter of a 16-byte bitmap and a list of byte indices. Charge one byte to indicate the format and index count.
2. Treat scale as part of the measurement apparatus. Divide all valid words by their greatest common positive integer divisor when it exceeds one. Restore by multiplication. Store the exact divisor in two bytes. Keep any missing marker outside this scaling.

Each wrapper gets its own version byte in place of the original version byte. Mask and divisor payloads, the inner coder parameters, headers and padding count toward the limit. No value can be rounded or dropped.

## Holdout and analysis

Use the first eight stations in lexicographic order, **March 2015 through February 2016**, the block between the training and original test years. None of these blocks trained the model or supplied this failure finding. Stations recur from training. This tests a different year at familiar sites. It is not a prospective time forecast. Use the same eight channels, scale and first 68 complete packets as the original protocol. Check identical bytes on every decode. The original four-site set is the development set for this idea.

For each packet, enumerate the old singles and pairs. A packet is **unresolved** only if none of those 30 outputs fits 96 bytes. On each unresolved packet with a missing value, compare the original, positions alone, scale alone and both. For each arm evaluate the same 20 pair recipes. Count the cases where only the joint intervention fits. This is a factorial engineering contrast on a fixed input. A rescue requires a real encoded packet that decodes exactly. It is not evidence of a new compression algorithm.

Separately, predict the sizes of each transformed packet with the frozen signal-only model from the primary comparison. Choose one pair and wrapper with the smallest total predicted size including wrapper overhead, breaking ties in favor of the earlier arm in the order above and the earlier pair in the original enumeration. The model sees descriptors of the transformed input and no new joint size. Report first retry hits, exhaustive best hits, individual-arm hits and intersection, paired wins, negative outcomes and channels. Evaluate a fixed first-difference plus Rice recipe with both wrappers and an analytic rule that always applies both wrappers with the learned pair selector. Reusing a model is valuable only if it beats simple rules on the stated task. Apply the same analysis separately to unresolved packets without missing markers. Report any negative result. Do not tune on the confirmation split.

A positive engineering result requires at least one exact new fit where exhaustive old search failed. A specific interaction finding additionally requires neither single intervention to fit under exhaustive search. A valid counterexample must retain every original measurement unit, location and missing code.
