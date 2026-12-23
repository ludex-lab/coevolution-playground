# experiments/2026-12-23

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-check-then-abstain-not-repair](mb-check-then-abstain-not-repair/) | [arXiv 2612.29853](https://arxiv.org/abs/2612.29853) | Stdlib toy, clean-room: synthetic extraction records with an identity check; forced_repair, abstain and provenance_gate compared on flagged records, and H1 HELD (0.7600, pre-run 0.5288); H2 FAILED (0.4867 < 0.55, pre-run 0.4973); H3 FAILED (gap 0.0979 < 0.107, pre-run 0.5623); H4 HELD (1.0000, pre-run 1.0000, sanity check); H5 HELD (0 and 0, pre-run 1.0000, sanity check). Toy only, not a paper reproduction. |
| [w62-empty-handoff-open-items](w62-empty-handoff-open-items/) | [arXiv 2612.35142](https://arxiv.org/abs/2612.35142) (idea only) | Stdlib toy, clean-room: synthetic chains of 5 handoff hops with EMPTY hops and drops; overwrite, carry, replay and fold readers scored separately, and H1 HELD (149/182 = 0.8187, pre-run 505/1000); H2 FAILED (carry 103/546 = 0.1886 > 9/50, pre-run 470/1000); H3 HELD (gap 172/273 = 0.6300, pre-run 476/1000); H4 HELD (gap 19/42 = 0.4524, pre-run 713/1000). Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
