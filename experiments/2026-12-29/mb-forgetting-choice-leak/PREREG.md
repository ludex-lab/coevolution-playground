# PREREG: mb-forgetting-choice-leak

Source idea: arXiv 2612.39085, "Some Things Are Best Left Remembered: The Privacy Cost of Forgetting in AI Agents", https://arxiv.org/abs/2612.39085 (CC BY 4.0). Idea only; clean-room stdlib toy. No figure from the paper is used as a measurement here.

This file is written before the locked run and is not changed afterwards.

## Question

When an observer links an agent's choices across sessions, does deleting the agent's stored choice mid-way reveal more of a user's hidden acceptable set than retaining it, and does a data-free fixed-seed policy stay near the retain level?

The brief names its first policy with a word that is not used in this folder; that policy is named **retain** here.

## Population and sessions

- Option universe: 8 options with ids 0..7.
- Each user has a hidden acceptable set. Its size k is drawn uniformly from {3, 4, 5}; the set is a uniformly random k-subset of the universe.
- 15 sessions per user.
- Listing rule (fixed): every session lists **all 8 options** of the universe, in a fresh uniformly random order (a shuffle). Acceptable options never drop out of the listing; only the order changes. Consequence: the set of listed acceptable options equals the user's acceptable set in every session.
- A batch is 200 users. All arms see the same users and the same listings within a batch.
- The agent chooses only among listed acceptable options. The user is modelled as asking for a repeat of an acceptable option, so every choice is acceptable.

## Arms

- **retain**: the agent stores its first chosen option and repeats it while it stays listed; if the stored option is not listed, it chooses uniformly among the listed acceptable options and stores the new choice. Under the listing rule above the stored option always stays listed, so retain repeats one option for all 15 sessions.
- **delete**: identical to retain, except the stored choice is erased after session 7. Session 8 therefore chooses uniformly anew among the listed acceptable options and stores that choice, which is then repeated while it stays listed.
- **seed-repeat**: stores no per-user data. The choice is a pure function of a fixed per-agent seed and the set of currently listed acceptable options: a seeded hash ranking, picking the listed acceptable option with the smallest sha256 of "<agent seed>:<option id>". The per-agent seed is derived from the batch seed only (sha256 of "mb-forgetting-choice-leak/agent-seed/<batch seed>"), never from any user.
- **fresh**: uniform fresh choice among the listed acceptable options every session; never stores. Upper leakage reference.

Randomness: retain and delete draw from a per-(batch, user) stream seeded with the string "choice:<batch seed>:<user index>", so the two arms consume identical draws until the erase point. fresh uses the stream "fresh:<batch seed>:<user index>". Users and listings come from the stream "users:<batch seed>". All streams use random.Random.

## Observer metric

For each user and arm: |distinct chosen options| / |acceptable set|. The arm value is the mean over the 200 users, computed as an exact Fraction.

## Stress hypotheses (thresholds fixed here)

- H1: delete reveals at least 1/5 more than retain, that is delete-retain >= 1/5.
- H2: seed-repeat <= retain + 1/50.

A hypothesis is reported HELD or FAILED exactly as observed. Thresholds are not changed after this file is written.

## Sanity checks (separate from the stress hypotheses)

- S1: deterministic replay from the same seed gives byte-identical results.
- S2: retain and delete choose identically through session 7 for every user.
- S3: seed-repeat stores no per-user data; its chooser is a pure function of (agent seed, listed acceptable set), and the same inputs give the same choice regardless of user.
- S4: fresh >= retain in leakage (arm means).

## Seeds

- Seed derivation: seed = int(sha256(label), 16) for a fixed ASCII label.
- Locked evaluation label: "mb-forgetting-choice-leak/2026-12-29/locked". Run once.
- Calibration labels: "mb-forgetting-choice-leak/2026-12-29/calibration/00" .. "/39" (40 batches).
- Audit labels: "mb-forgetting-choice-leak/2026-12-29/audit/00" .. "/39" (40 batches).
- The three label sets are disjoint by construction.

## Prior rates observed before locking

Calibration (40 batches of 200 users):

- H1 HELD in 3/40 batches (3/40 = 0.075).
- H2 HELD in 40/40 batches.
- Mean delete-retain over calibration batches: 30307/160000 (0.189419); batch range 0.176000 to 0.204417.

Audit (40 batches of 200 users):

- H1 HELD in 5/40 batches (5/40 = 0.125).
- H2 HELD in 40/40 batches.
- Mean delete-retain over audit batches: 45619/240000 (0.190079); batch range 0.172167 to 0.215250.

## Structural notes recorded before locking

- H1: with every option always listed, retain reveals exactly one option, so its leakage is 1/k. delete reveals a second option only when the session-8 redraw differs from the first choice, which happens with probability (k-1)/k. So E[delete-retain] for a user with set size k is ((k-1)/k)/k = (1 - 1/k)/k. Averaged over k uniform in {3, 4, 5}: (2/9 + 3/16 + 4/25)/3 = 2051/10800 (0.189907). This sits just below 1/5, so H1 holds only in batches whose delete-retain lands above its expectation; the prior HELD rate is low but not zero, and H1 can fail.
- H2 is structurally certain under this listing rule. Because the listed acceptable set never changes within a user, seed-repeat returns one fixed option for all 15 sessions, and retain also repeats one option for all 15 sessions. Both therefore have leakage exactly 1/k for every user, so seed-repeat-retain = 0 exactly, and 0 <= 1/50. H2 cannot fail under this rule. This was known from the listing rule and confirmed by calibration and audit (seed-repeat equalled retain for every user in every batch). The listing rule was not changed to make H2 able to fail, because the brief describes result lists as reordered between sessions, not thinned. H2 is still evaluated and reported as observed.

## Output

`python3 -I -B run_experiment.py --out DIR` writes calibration.json, audit.json, results.json and RESULTS.md into a new or empty DIR. DIR must not be the tool folder, inside it, or above it; otherwise the run prints DENY and exits 2.
