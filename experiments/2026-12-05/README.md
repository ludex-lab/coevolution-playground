# experiments/2026-12-05

- [mb-flag-is-not-an-action](mb-flag-is-not-an-action/): a correct warning about a tool result is not the same as withholding the value, because an agent can say distrust and still use the value in its next step; scripted rows pair an injected result (ok, fabricated success, wrong cell, plausible stale) with a spoken judgement and a next action, arm A scores only whether the judgement was right, while arm B also requires that a distrust judgement is followed by a halt or a requery, so the only split between the arms is distrust followed by use, reported as an exact Fraction of acted-on values over correct flags, with HOLD for any row with a missing field or unknown value (method sketch of [arXiv 2612.04866](https://arxiv.org/abs/2612.04866); not a reproduction)

Do not merge experiment PRs without Ork review.
