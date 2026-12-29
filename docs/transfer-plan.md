# Challenging a representation-dependent result

28 December 2026. Written after seeing the primary, confirmation and exploratory channel comparisons. The external data have been downloaded and their first records, precision, missing counts and ranges inspected. No compression results on either external file have been computed. This is an additional test, not a replacement for the original plan.

## Rival explanation

A missing marker and an integer measurement grid can make prediction expensive for unrelated reasons. In the engineering study, tenths were assigned to the particulate streams because the archive contains non-integers. Some sites happen to use a coarser reporting grid. If the source already uses the coarsest common units, removing a common factor may have little value. A simple alternative is to normalize the whole channel once. That requires a common exact divisor across the channel. On the eight confirmation sites together, this is 100 for CO, 1 for both particulate streams and 1 for the rest.

## Two independent files and a paired change of units

- In [Beijing PM2.5, Song Chen (2015)](https://doi.org/10.24432/C5JS49), use all 43,824 hourly rows of the embassy particulate series. Use whole units in the native condition. Also replay the same series in tenths, with no change in source precision.
- In [Air Quality, S. De Vito (2008)](https://doi.org/10.24432/C59K5F), use all 9,357 dated rows of the CSV mirror in file order. The UCI description gives 9,358, so the mirror count is explicit. Keep all 13 numeric channels and flag -200 as missing. Use whole units for the nine-or-fewer integer channels, tenths for CO(GT), C6H6(GT), T and RH, and ten-thousandths for AH. Repeat with a factor of ten for the integer channels. Leave decimal channels unchanged in both arms. Use no interpolation outside the reversible encoder. Date and time columns are metadata.
- In both files use consecutive 128-sample blocks and omit incomplete tails. The native units preserve the displayed decimal precision of each column, not necessarily the true physical resolution. The paired tenths condition intentionally introduces redundant factors to test representation dependence. Both conditions represent exactly the same observations. Each channel's unit convention is available to encoder and decoder.

Keep the old models and 96-byte budget. The main population has at least one missing marker and no fit among the original 30 methods. Run all four intervention arms and count the cases requiring both. Also report the first predicted repair count, 10% interaction ranking and 10% repair ranking. Distinguish zero opportunities from poor rankings. Report both the changing eligible denominators and the common set of input indices. No external file is used to update weights.

Assess the confirmation set after pre-dividing all CO values by 100, the only common whole-channel factor. This control uses knowledge of the complete channel for a representation sensitivity check. It is not an available prior for forecasting. Use all packets with gaps and rerun the same eligibility screen. Count new effects lost, kept or gained. The exact original main comparison stays intact.
