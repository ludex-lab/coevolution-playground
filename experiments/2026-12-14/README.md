# 2026-12-14 One-day experiment: Intervened Partial Replay (IPR) for agent trajectory repair

Source: arXiv 2612.17271 (https://arxiv.org/abs/2612.17271), Modasiya, Xian, Alaa, Abbasi-Asl. No code link found.

## Idea

When a multi-turn agent trajectory fails, an external intervenor agent localizes the failure onset, proposes N (best-of-N) short instruction interventions inserted at that turn, and only the suffix is replayed (partial replay, not full reroll). Paper reports large relative success gains on tau-bench (airline/retail) and CRAFT-MD with cheap models.

## Scope (1 day)

A toy harness, no tau-bench: 20-30 logged or synthetic failed trajectories (JSON turns) from our own agent loops; stub/mock or one cheap model as worker; intervenor proposes N=3 interventions at the failure turn; replay suffix only; compare success vs. no-intervention baseline and count model calls vs. full reroll.

## Next step (today)

1. Define trajectory JSON schema + success checker (script, deterministic). 2. Write replay(trajectory, turn, intervention). 3. Run baseline vs Bo3 on the set, record success rate and call counts in results.md.

## Done-when

- Script runs end to end with one command and prints baseline SR, IPR Bo3 SR, and call counts.
- Results file committed; success checked mechanically (script), not by eyeballing.
- Note on whether late-inserted interventions fail (paper's E.3 case).

## Caveats

Paper evidence is self-reported, no released code; intervention quality depends on intervenor model; sims of user agent are noisy.

## Lab Dig 2

- [w56-eval-design-multiverse](w56-eval-design-multiverse/): Track: 하네스·거버넌스. A stdlib multiverse gate that expands our own evaluation design choices (score format, scale, threshold, fixture order, sample size, per-design decision rule) as a full grid over a fixed synthetic score table, compares each design's single conclusion with the baseline's, and reports the exact flip rate, reversals, a one-factor sweep, an interaction label, per-dimension pair flip rates and the most fragile dimensions; it escalates fragile and interaction-only cases and holds unmeasured ones. Idea only from NeurIPS 2026 oral 138977 / arXiv 2612.15599 (CC BY-NC-ND 4.0; repo code under Microsoft Research License Terms, read as citation only); zero copied code; no paper number reproduced; no real or demographic data.

Do not merge experiment PRs without Ork review.
