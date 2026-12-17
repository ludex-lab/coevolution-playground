# experiments/2026-12-16

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-instruction-drift](mb-instruction-drift/) | [arXiv 2612.21020](https://arxiv.org/abs/2612.21020) | Stdlib toy: synthetic specs of typed constraints go through scripted 3-4 hop handoff chains; exposure (how often each change type occurs) vs impact (matched repair minus control repair). Hypothesis 'supported', tops differ in 4/5 preset settings, but near-guaranteed by construction (the penalty table fixes the impact top at number_change, so tops differ exactly when the exposure top is not number_change); the preregistration is not independently timestamped. The impact ranking is the same in all five. Toy only, not a paper reproduction. |
| [w59-anchor-shift-per-caretaker](w59-anchor-shift-per-caretaker/) | [arXiv 2610.02702v2](https://arxiv.org/abs/2610.02702v2), [arXiv 2610.17723v1](https://arxiv.org/abs/2610.17723v1) | Per-caretaker anchoring on a visible prior answer, exact Fractions, caretakers reported separately. Main run H1 HELD (false flag C1 1/200 <= 1/10 bound met, detection C3 189/200 >= 9/10); sensitivity run H1 FAILED (detection C3 174/200 = 87/100 < 9/10 at noise q = 1/5). Sample-size limit: n = 40 items per caretaker. Prereg v2 and code in an earlier commit than the results; build rerun matches the prototype. Mutants 24/24 killed. |

Do not merge experiment PRs without Ork review.
