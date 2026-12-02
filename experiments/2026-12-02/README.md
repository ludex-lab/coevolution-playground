# experiments/2026-12-02

- [mb-well-formed-is-not-useful](mb-well-formed-is-not-useful/): a typed probability can pass every form check and still decide worse than the base rate; arm A checks form only (exact types, finite, in [0, 1], a Choice summing to 1 within 1e-06), while arm B scores the question type the run acts on against the gold and an always-majority base-rate policy (exactly matching the base rate fails) and fails a run whose better question type reverses between runs of the same system name on the same task (method sketch of [arXiv 2611.40528](https://arxiv.org/abs/2611.40528); not a reproduction)
- [w41-local-guarantee-is-not-composed](w41-local-guarantee-is-not-composed/): three components can each stay within their own cap and still overrun the one budget they share; arm A checks each component against its own cap only and never sums, while arm B also compares the exact joint total with the shared cap (over means strictly greater; a total exactly at the cap is within) and fails `shared_overrun` (method sketch of [arXiv 2611.39149](https://arxiv.org/abs/2611.39149); not a reproduction)

Do not merge experiment PRs without Ork review.
