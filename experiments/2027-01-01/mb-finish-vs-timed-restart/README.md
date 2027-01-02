# mb-finish-vs-timed-restart

This toy uses hand-written rules and does not reproduce the paper's results.

Idea source: [Same Agent, Same Task, Different Outcome: What Can a Harness Recover from Coding-Agent Run-to-Run Variance?](https://arxiv.org/abs/2612.47484) (CC BY 4.0). Clean-room Python standard library only; zero model calls.

H1 HELD: finish 7/8, timed_restart 67/80, mean paired difference finish − timed_restart 3/80 (SE 0.054667); reference single_attempt success 51/80; one hand-written duration/failure model; says nothing about real coding agents.

See [PREREG.md](PREREG.md), [RESULTS.md](RESULTS.md) and [results.json](results.json).

## Prior estimates

- primary block for calibration: H1 HELD: finish 4/5, timed_restart 63/80, mean paired difference finish − timed_restart 1/80 (SE 0.051845); reference single_attempt success 11/20; one hand-written duration/failure model; says nothing about real coding agents
- calibration, 40 disjoint batches of 80: prior H1 HELD rate 33/40 = 33/40; mean paired difference 89/1600; mean finish 1313/1600; mean timed_restart 153/200; reference single_attempt success 1953/3200; one hand-written duration/failure model; says nothing about real coding agents
- primary block for audit: H1 HELD: finish 17/20, timed_restart 57/80, mean paired difference finish − timed_restart 11/80 (SE 0.058309); reference single_attempt success 53/80; one hand-written duration/failure model; says nothing about real coding agents
- audit, 40 disjoint batches of 80: prior H1 HELD rate 34/40 = 17/20; mean paired difference 243/3200; mean finish 681/800; mean timed_restart 2481/3200; reference single_attempt success 16/25; one hand-written duration/failure model; says nothing about real coding agents

## Disclosure

R first ran an unpaired version, then paired; R ran 2–20 episodes per seed as sensitivity checks; R tried two other toys first; R's development result was finish 0.7875, restart 0.7250, diff 0.0625 (SE 0.0650). This is a fresh-seed run of R's design, not an independent test.

## Commands

Run from the experiment folder:

```sh
python3 -I -B -m unittest
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```

Implementation complete, not self-verified.
