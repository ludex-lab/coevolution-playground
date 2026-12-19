# experiments/2026-12-17

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-placebo-paired-influence](mb-placebo-paired-influence/) | [arXiv 2612.23655](https://arxiv.org/abs/2612.23655) | Stdlib toy, clean-room: synthetic cases with targeted and matched control edits; a scorer that reads only the observations recovers the top type of a hidden penalty table drawn from a preregistered seed. H1 HELD (recovered top matches hidden top in 5/5 settings, threshold 4/5); H2 HELD (zero-effect control interval covers 0 in 5/5 settings). FIX 5 decision rule HELD. H1 is a sanity check (≈99% expected to hold), not evidence: P(H1 HELD \| working scorer) ≈ 0.987, ≈ 0.69 at half the gap, ≈ 0.016 by chance. H2's 5/5-coverage rule holds with only ≈ 0.71 for a correct scorer, so an H2 failure would not be very informative. This repeats #206's predictable-result weakness; a gap chosen for how informative the test is, an H2 rule calibrated across the 5 settings, and a fresh seed are deferred to the next prereg. Naive targeted-only estimate picks the hidden top in 3/5. Toy only, not a paper reproduction. |
| [w60-prereg-informativeness-gate](w60-prereg-informativeness-gate/) | [arXiv 2612.15554](https://arxiv.org/abs/2612.15554), [arXiv 2608.15286](https://arxiv.org/abs/2608.15286) (ideas only, clean-room) | Stdlib prereg informativeness gate (prereg W60-P1): exact two-stage P(HELD) with Fractions under lab bounds pinned in source. Stamp A fdb5163d…8853, Ork receipt ORK-RECEIPT-001.txt, Stamp B seed 620215654 (fresh). The post-Stamp-B run of the W60 H1 two-stage design gives ESCALATE refuse_uninformative (exit 1): H1a working ~0.733069, H1b working ~0.635912, rule ALL working ~0.466167, status=underpowered. Earlier W60 H1 FAILED stays reported exactly: the prereg stated P(H1 HELD \| working) ~0.744136, which assumes an exact pilot; the actual value is ≈ 0.47 (two-stage ~0.466167), below power_floor 1/2. Toy only. |

## Receipt inventory
```
receipt ORK-RECEIPT-001.txt stamp-a-sha256:fdb5163dda65e44804a9d1a1c5d01c6817a7013c25de0e3779dfb28685548853 outcome:accepted reason:w60-p1-first-submission
```

Do not merge experiment PRs without Ork review.
