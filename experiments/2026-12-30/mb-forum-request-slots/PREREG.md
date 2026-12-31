# PREREG: mb-forum-request-slots

Clean-room stdlib toy, idea only, loosely inspired by arXiv 2612.45269 (Decorum: Rule Evolution in Multi-Agent Forums). The paper's repository has no licence; its code was not read or copied. This toy tests one fixed hand-written rule; it does not evolve rules and does not reproduce the paper's results. Zero model calls.

## Disclosure

The parameters and the 1/5 threshold were chosen after exploratory runs, so this is a replication on fresh seeds rather than an independent test. No parameter and no threshold is changed after this file is frozen.

## Question

In a forum with fixed message capacity, does reserving one of three slots for a request raise the share of agents that hold all the facts they need, compared with random broadcast, and how does that compare with a simpler no-repeat rule that uses no requests?

## Setup

- 8 agents, 12 facts, 16 rounds (r = 0..15), 3 slots per round.
- Initial holders: for each fact, two holders are drawn independently and uniformly from the 8 agents, with replacement, so the two holders may coincide. A fact drawn twice for the same agent is simply held once by that agent.
- Needs: each agent needs 4 distinct facts, drawn uniformly without replacement from the 12 facts. Needs may include facts the agent already holds.
- Listening: each agent listens in each round with probability 1/2, drawn independently. A listening agent receives every fact posted in that round at the end of the round. A non-listening agent receives nothing that round.
- Knowledge only grows. Agents never lose a fact and never forget a need.
- Rotation: the three slots of round r go to agents (3r) mod 8, (3r+1) mod 8 and (3r+2) mod 8, in that order.
- Speakers choose from the facts they know at the start of the round. Facts posted earlier in the same round are not known to later speakers until the end of the round.
- A speaker with no known facts posts nothing; its slot carries no fact.
- Every agent counts in the metric; nothing is excluded for abstaining.

## Arms

- `request`: the first rotating agent is the requester. It requests one fact chosen uniformly from the facts it still needs (needed and not held); the slot is empty if it needs nothing. A request is not a fact post. The second and third rotating agents speak. Each speaker posts the most recently requested fact that it knows and that was not yet posted this round, looking only at the six-request window; if there is no such fact, it posts a fact chosen uniformly from its known facts (the fallback). Fallback choices may repeat a fact already posted this round.
- Six-request window: the six most recent non-empty requests, including the current round's request if it is non-empty. Empty request slots are not entries. Requests are not removed after being answered. Speakers see requests whether or not they listen that round.
- `random` (baseline): the three rotating agents each post one fact chosen uniformly from their known facts.
- `no-repeat` (stronger reference): the three rotating agents, no requests. Each speaker posts a fact chosen uniformly among its known facts that were never posted in any earlier slot of the run, including earlier slots of the current round. If it has no such fact, the fallback is a fact chosen uniformly from its known facts.
- `random-2` (control): two speakers, the second and third of the same rotating agents used by `request`, so the fact posters match `request`. Each posts one fact chosen uniformly from its known facts.
- `random-copy`: a second copy of `random` with the same choice stream. Its difference from `random` must be exactly 0. It is a control, not a hypothesis.

## Streams

- The world (initial holders, needs, listening) comes from one `random.Random` stream per seed. Each arm's choices come from its own `random.Random` stream, labelled by arm. `random-copy` uses the `random` label.
- Each stream seed is the integer value of the sha256 digest of a labelled string: `world|<seed>` or `choice|<arm>|<seed>`.
- Sets are iterated in sorted order before any uniform choice, so results do not depend on set ordering.
- All arms of a seed use the same world.

## Seeds

- Locked seeds: 100 seeds, seed i = integer value of sha256(`mb-forum-request-slots|locked|2026-12-30|i`) for i = 0..99.
- Calibration: 40 batches of 100 seeds, seed b,i = the integer value of the digest of `mb-forum-request-slots|calibration|2026-12-30|b|i`.
- Audit: 40 batches of 100 seeds, seed b,i = the integer value of the digest of `mb-forum-request-slots|audit|2026-12-30|b|i`.
- The locked, calibration and audit sets are pairwise disjoint (checked before this file was frozen).
- The locked seeds are run once, after this file and the code are frozen.

## Metric

Total agents (of 800 = 100 seeds x 8 agents) that hold all 4 of their needed facts after round 16, divided by 800, as an exact Fraction. Differences are exact Fractions.

## Hypothesis

H1: request - random >= 1/5. Any smaller difference is FAILED. Equality holds. Controls are not hypotheses.

Wherever the H1 outcome is reported, the request - no-repeat difference is reported beside it, with the caveat that beating random broadcast does not show that requests themselves add value.

## Prior rates (measured before locking, not used to retune)

Prior HELD rate = share of the 40 batches in which H1 holds.

- Calibration prior HELD rate: 23/40 (23 of 40 batches); mean request - random = 3307/16000; mean request - no-repeat = -633/16000; beating random broadcast does not show that requests themselves add value.
- Audit prior HELD rate: 21/40 (21 of 40 batches); mean request - random = 41/200; mean request - no-repeat = -1211/32000; beating random broadcast does not show that requests themselves add value.

Neither rate is 0/40 or 40/40. The prior means sit close to the 1/5 bar, so either outcome is plausible on the locked seeds. No parameter or threshold was changed after these rates were measured.

## Sanity checks (separate from the hypothesis)

- Deterministic replay from the same seed.
- A second copy of `random` differs by exactly 0.
- No round exceeds 3 slots, and `request` posts at most 2 facts per round.
- No agent loses a fact.
- All arms start from identical facts, needs and listening draws.
