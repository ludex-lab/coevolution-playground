# experiments/2026-12-01

- [mb-not-used-elsewhere-is-not-unused](mb-not-used-elsewhere-is-not-unused/): a reverse lookup that asks only whether another module uses a declaration can call it deletable while its own module still uses it; arm A marks a declaration deletable when no other module refers to it, while arm B reads the full use-index (same-module uses included, a self-reference alone not counted, uses from declarations the same change removes not counted) and fails the delete if any surviving declaration still uses it (method sketch of [arXiv 2611.37167](https://arxiv.org/abs/2611.37167); not a reproduction)
- [w40-fold-171-172-lows](w40-fold-171-172-lows/): a fold of #171 and #172, not a new experiment; a new self-contained folder closes their five deferred items (a world_after trap for the stale-cert arm A, no shared intersection code between classify and arm B, no unreachable cert_already_unsafe branch, exact field names that refuse Name, ZIP and 'zip ', and a measured arm C at l=2 that fails the 3 homogeneous asthma rows), and the merged #171 and #172 folders are unchanged

Do not merge experiment PRs without Ork review.
