# experiments/2026-12-17

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-placebo-paired-influence](mb-placebo-paired-influence/) | [arXiv 2612.23655](https://arxiv.org/abs/2612.23655) | Stdlib toy, clean-room: synthetic cases with targeted and matched control edits; a scorer that reads only the observations recovers the top type of a hidden penalty table drawn from a preregistered seed. H1 HELD (recovered top matches hidden top in 5/5 settings, threshold 4/5); H2 HELD (zero-effect control interval covers 0 in 5/5 settings). FIX 5 decision rule HELD. H1 is a sanity check (≈99% expected to hold), not evidence: P(H1 HELD \| working scorer) ≈ 0.987, ≈ 0.69 at half the gap, ≈ 0.016 by chance. H2's 5/5-coverage rule holds with only ≈ 0.71 for a correct scorer, so an H2 failure would not be very informative. This repeats #206's predictable-result weakness; a gap chosen for how informative the test is, an H2 rule calibrated across the 5 settings, and a fresh seed are deferred to the next prereg. Naive targeted-only estimate picks the hidden top in 3/5. Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
