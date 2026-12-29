# mb-forgetting-choice-leak

Clean-room stdlib toy inspired by arXiv 2612.39085, "Some Things Are Best Left Remembered: The Privacy Cost of Forgetting in AI Agents", https://arxiv.org/abs/2612.39085 (CC BY 4.0, idea only). Zero model calls. No figure from the paper is reported here as a measurement.

## Question

When an observer links an agent's choices across sessions, does deleting the agent's stored choice mid-way reveal more of a user's hidden acceptable set than retaining it, and does a data-free fixed-seed policy stay near the retain level?

The brief's first policy is here named retain.

## Arms

- Users: 200 per batch. Each user has a hidden acceptable set of 3, 4 or 5 options from a universe of 8. 15 sessions. Every session lists all 8 options in a fresh random order, so acceptable options never drop out; only the order changes.
- retain: stores the first chosen acceptable option and repeats it while it stays listed.
- delete: identical to retain, but the stored choice is erased after session 7, so session 8 chooses anew and stores the new choice.
- seed-repeat: stores no per-user data; the choice is a seeded hash ranking over option ids, a pure function of a fixed per-agent seed and the set of listed acceptable options.
- fresh: uniform fresh choice among listed acceptable options every session; upper leakage reference.

Observer metric: per user, |distinct chosen options| / |acceptable set|; arm value is the per-user mean as an exact fraction.

## How to reproduce

```
python3 -I -B -m unittest
python3 -I -B run_experiment.py --out OUT_DIR
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```

`OUT_DIR` must be a new or empty folder and must not be the tool folder, inside it, or above it; otherwise the run prints DENY and exits 2. The run writes calibration.json, audit.json, results.json and RESULTS.md. The locked seed is int(sha256("mb-forgetting-choice-leak/2026-12-29/locked"), 16). PREREG.md records the full fixed setup, written before the locked run.

## Locked results

Locked seed: 88866813263120273561915471754816541519786872205566762005589981579093404826007

Digest of PREREG.md: 09d41d8a15eacae8194c7fec35f5c3ca247652ac2d5b6e26dc3c57801337e1e9

| arm | exact | decimal |
|---|---|---|
| retain | 3151/12000 | 0.262583 |
| delete | 1381/3000 | 0.460333 |
| seed-repeat | 3151/12000 | 0.262583 |
| fresh | 979/1000 | 0.979000 |
| delete-retain | 791/4000 | 0.197750 |
| seed-repeat-retain | 0/1 | 0.000000 |

## Stress hypotheses

- H1: delete reveals at least 1/5 more than retain (delete-retain >= 1/5). Observed 791/4000 (0.197750). **FAILED**.
- H2: seed-repeat <= retain + 1/50. Observed seed-repeat-retain 0/1 (0.000000). **HELD**.

H2 is structurally certain under the fixed listing rule: with every option always listed, seed-repeat and retain each repeat one option for all 15 sessions, so both have leakage 1/k for every user and seed-repeat-retain is exactly 0. This was recorded in PREREG.md before the locked run. On the locked batch, seed-repeat equalled retain for 200/200 users.

## Prior HELD rates (disjoint seed sets, recorded in PREREG.md)

| set | batches | H1 HELD | H2 HELD | mean delete-retain |
|---|---|---|---|---|
| calibration | 40 | 3/40 (0.075000) | 40/40 (1.000000) | 30307/160000 (0.189419) |
| audit | 40 | 5/40 (0.125000) | 40/40 (1.000000) | 45619/240000 (0.190079) |

## Sanity checks

- S1 deterministic replay from the same seed: byte-identical results. True.
- S2 retain and delete choose identically through session 7 for every user. True.
- S3 seed-repeat stores no per-user data: its chooser is a pure function of (agent seed, listed acceptable set); tested in test_choice_leak.py. True.
- S4 fresh >= retain in leakage: 979/1000 >= 3151/12000. True.

## Files

- PREREG.md: fixed setup, seeds, thresholds, prior rates, structural notes.
- choice_leak.py: generator, arms, metric.
- run_experiment.py: guarded runner.
- commit_order_check.py: commit order check plus SHA256SUMS binding check.
- test_choice_leak.py: unit tests.
- calibration.json, audit.json, results.json, RESULTS.md: outputs of the run.
- SHA256SUMS: binds every file in this folder and the day README.

Implementation complete, not self-verified.
