# experiments/2026-12-18

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-indexical-memory-merges](mb-indexical-memory-merges/) | [arXiv 2612.25673](https://arxiv.org/abs/2612.25673) | Stdlib toy, clean-room: 120 synthetic paired histories (relative vs explicit reference, 4 strata) scored on 3 rule-based memory stores. M1 HELD (sanity check: phrase_keyed false-merge delta 0.500 on strata 1-2); H1 HELD (quoted speech: speaker_only wrong-speaker delta 1.000, context_scoped reduction 1.000; largely fixed by construction); H2 FAILED (3-speaker ceiling: context_scoped relative total miss 0.283 from abstaining on unaddressed "your" turns, threshold 0.15). Monte Carlo over 2000 regenerated datasets: M1 held 1.000, H1 held 1.000, H2 held 0.000, so all three outcomes are essentially predetermined for these stores, repeating the predictable-result weakness of #206 and #208. Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
