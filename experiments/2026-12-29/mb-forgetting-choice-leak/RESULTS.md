# RESULTS: mb-forgetting-choice-leak

Digest of PREREG.md: 09d41d8a15eacae8194c7fec35f5c3ca247652ac2d5b6e26dc3c57801337e1e9
Locked label: mb-forgetting-choice-leak/2026-12-29/locked
Locked seed: 88866813263120273561915471754816541519786872205566762005589981579093404826007
Users: 200

## Locked leakage (per-user mean, exact fraction)

| arm | exact | decimal |
|---|---|---|
| retain | 3151/12000 | 0.262583 |
| delete | 1381/3000 | 0.460333 |
| seed-repeat | 3151/12000 | 0.262583 |
| fresh | 979/1000 | 0.979000 |
| delete-retain | 791/4000 | 0.197750 |
| seed-repeat-retain | 0/1 | 0.000000 |

## Stress hypotheses

- H1: delete-retain >= 1/5. Observed 791/4000 (0.197750). FAILED.
- H2: seed-repeat <= retain + 1/50. Observed seed-repeat-retain 0/1 (0.000000). HELD.

## Sanity checks

- S2_retain_delete_identical_through_session_7: True
- S4_fresh_at_least_retain: True
- seed_repeat_equals_retain_user_count: 200
- S1_deterministic_replay_byte_identical: True

## Prior HELD rates (disjoint seed sets)

- calibration: 40 batches of 200 users; H1 HELD 3/40 (3/40); H2 HELD 40/40 (1/1); mean delete-retain 30307/160000
- audit: 40 batches of 200 users; H1 HELD 5/40 (1/8); H2 HELD 40/40 (1/1); mean delete-retain 45619/240000

Implementation complete, not self-verified.
