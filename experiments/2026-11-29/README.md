# experiments/2026-11-29

- [mb-answer-vs-witness](mb-answer-vs-witness/): a claimed answer is not a verified one unless the review's verifier admits a witness; arm A scores the answer only and passes a right answer carried by a forged path or an open closed set, while arm B reads no key and passes only claims whose path or closed-set witness checks against the frozen graph (method sketch of [arXiv 2611.33676](https://arxiv.org/abs/2611.33676); not a reproduction)
- [w38-stale-cert-misses-new-risk](w38-stale-cert-misses-new-risk/): a stale safety certificate is not a proof after a new risk appears; arm A reads only the certificate's own world and passes a certificate whose certified-safe cell now holds a new obstacle, while arm B re-checks the certified cells against the current world and fails that case as stale_misses_new_risk but still passes changes outside the certificate and repaired certificates (method sketch of [arXiv 2611.33813](https://arxiv.org/abs/2611.33813); not a reproduction)

Do not merge experiment PRs without Ork review.
