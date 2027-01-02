# Results: mb-finish-vs-timed-restart

H1 HELD: finish 7/8, timed_restart 67/80, mean paired difference finish − timed_restart 3/80 (SE 0.054667); reference single_attempt success 51/80; one hand-written duration/failure model; says nothing about real coding agents.

## Preregistration evidence

Commit 1: `b8323714bbb65d3b689405a0d65de07aa0de387e`

Recorded git ls-remote output:

```text
b8323714bbb65d3b689405a0d65de07aa0de387e	refs/heads/2027-01-01/mb-finish-vs-timed-restart
```

PREREG digest (SHA-256): `d697d5b3c31fc732263fd78d4cd273e5f143c0d0d36dcd2d216b2f308ebd924b`

Seed source: locked; one episode per seed.

## Success rates

| arm | successes | episodes | success rate |
|---|---|---|---|
| finish | 70 | 80 | 7/8 |
| timed_restart | 67 | 80 | 67/80 |
| single_attempt | 51 | 80 | 51/80 |

## Paired comparison

- Mean paired difference finish − timed_restart: 3/80
- Sample variance of per-seed paired differences: 1511/6320
- Variance of the mean difference: 1511/505600
- Standard error: 0.054667
- Finish wins: 11; ties: 61; finish losses: 8

## Prior estimates

- primary block for calibration: H1 HELD: finish 4/5, timed_restart 63/80, mean paired difference finish − timed_restart 1/80 (SE 0.051845); reference single_attempt success 11/20; one hand-written duration/failure model; says nothing about real coding agents
- calibration, 40 disjoint batches of 80: prior H1 HELD rate 33/40 = 33/40; mean paired difference 89/1600; mean finish 1313/1600; mean timed_restart 153/200; reference single_attempt success 1953/3200; one hand-written duration/failure model; says nothing about real coding agents
- primary block for audit: H1 HELD: finish 17/20, timed_restart 57/80, mean paired difference finish − timed_restart 11/80 (SE 0.058309); reference single_attempt success 53/80; one hand-written duration/failure model; says nothing about real coding agents
- audit, 40 disjoint batches of 80: prior H1 HELD rate 34/40 = 17/20; mean paired difference 243/3200; mean finish 681/800; mean timed_restart 2481/3200; reference single_attempt success 16/25; one hand-written duration/failure model; says nothing about real coding agents

## Sanity checks

These checks are separate from the hypothesis.

- deterministic replay: OK — newly generated sequences and reruns compared with 80 recorded episodes; mismatches 0
- two copies of finish differ by exactly zero: OK — two separate runs per seed; difference total 0; nonzero differences 0
- total time used never exceeds 8 in any arm: OK — all three arms inspected; violations 0; maximum time used 8
- an abandoned attempt never succeeds: OK — abandoned attempts inspected, including manual sequences: 148; violations 0
- manual sequences give the expected outcome in each arm: OK — 10 manual sequences across three arms; mismatches 0
- both arms read the same attempt sequence: OK — every recorded trace input compared with a newly generated sequence for the same seed; mismatches 0

| manual sequence | finish (success, time) | timed_restart (success, time) | single_attempt (success, time) |
|---|---|---|---|
| slow success first | 1, 4 | 1, 3 | 1, 4 |
| slow success beats restart | 1, 6 | 0, 8 | 1, 6 |
| fast success first | 1, 2 | 1, 2 | 1, 2 |
| slow failure then fast success | 1, 7 | 1, 4 | 0, 5 |
| slow failure then discarded fast success | 1, 8 | 0, 8 | 0, 5 |
| fast failure then slow success | 1, 7 | 0, 8 | 0, 1 |
| restart frees time for a later success | 1, 6 | 1, 5 | 1, 6 |
| success does not fit remaining budget | 0, 8 | 1, 5 | 0, 6 |
| one unit remains at abandonment | 1, 5 | 0, 8 | 0, 1 |
| exact budget ends in failure | 0, 8 | 0, 8 | 0, 2 |

## Disclosure

R first ran an unpaired version, then paired; R ran 2–20 episodes per seed as sensitivity checks; R tried two other toys first; R's development result was finish 0.7875, restart 0.7250, diff 0.0625 (SE 0.0650). This is a fresh-seed run of R's design, not an independent test.

## Harness limits

The only simulated limit is the time budget of 8 units per episode. The locked run was executed once from a local copy of the commit-1 files laid out like the repository, not from a repository checkout. The ls-remote line was supplied from the push step as an input file, and this program checks only its one-line format and that its hash equals the commit-1 hash, without querying the remote. The claim that commit 1 was pushed before the locked run rests on the push-step record (ls-remote captured 2026-12-31 23:28:32 UTC, locked run started 23:28:55 UTC) and is not independently checked by the code.

The harness lines above were edited by hand after generation in a third commit, because the generator in commit 1 writes the earlier wording and commit-1 code must stay unchanged.
