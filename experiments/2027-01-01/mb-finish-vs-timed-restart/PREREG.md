# Preregistration: mb-finish-vs-timed-restart

Idea source: https://arxiv.org/abs/2612.47484 (CC BY 4.0). This toy uses hand-written rules and does not reproduce the paper's results. It is a clean-room Python standard-library toy with zero model calls.

## Question

At equal time budget, does letting each attempt finish succeed more often than abandoning long attempts on a timer and restarting?

## Setup and attempt generation

- Each seed gives one episode. Each arm has a budget of 8 simulated integer time units in that episode.
- LABEL is mb-finish-vs-timed-restart-2027-01-01.
- For each seed, form the UTF-8 string LABEL + ":attempts:" + decimal seed. Convert its SHA-256 digest, read as a big-endian integer, into the initial value of an independent Python random.Random stream.
- Generate exactly 8 attempts, indexed k = 0 through 7, before running any arm. Every attempt consumes at least 1 unit, so 8 attempts suffice.
- For each attempt, always draw three values in this order:
  1. Slow flag: random draw randrange(5); slow if the draw is less than 2 (probability 2/5).
  2. Duration: randint(4, 6) if slow, otherwise randint(1, 3), both inclusive and uniform.
  3. Failure outcome: random draw randrange(20); failed if the draw is less than 11 for slow (11/20) or less than 5 for fast (1/4).
- All three values are drawn for every pre-generated attempt, including attempts that an arm later abandons or never reaches.
- All three arms receive the same immutable tuple of attempts and start at attempt 0, proceeding in order.

## Arms and budget consumption

- finish: run each attempt for its full duration if that duration fits in the remaining budget. Stop on success. After a completed failure, start the next attempt if budget remains.
- timed_restart: if duration > 2, abandon the attempt. It consumes min(2, remaining) units and fails, regardless of its pre-drawn outcome. If duration is 1 or 2, run it normally. Retry after abandonment or completed failure while budget remains.
- single_attempt: run attempt 0 only, under the same budget and the same completion rules as finish. This is a reference, not a hypothesis.
- An attempt that is not abandoned by the timer and whose duration exceeds the remaining budget consumes all remaining budget and fails, even if its pre-drawn outcome was a success.
- An attempt whose duration equals the remaining budget completes normally. Its pre-drawn outcome determines success or failure.
- Restarts cost zero additional time. The episode stops immediately on success, when the budget reaches zero, or after the single attempt in single_attempt.
- Simulation, counts, rates, differences and variances use integers and exact fractions.Fraction values. No clocks are used. Fractions are written in lowest terms as numerator/denominator, or as an integer when the denominator is 1.

## Seeds

Groups are locked, calibration, audit and test, with respective offsets 1,000,000,001; 11,000,000,001; 21,000,000,001; and 31,000,000,001. All are above 1,000,000,000 and disjoint from R's development seeds 6000–6079.

For a group, batch index i and position j (0 through 79), slot = i * 80 + j, with 0 <= slot < 10,000. Form the UTF-8 string LABEL + ":" + group + ":" + decimal i + ":" + decimal j. The seed equals the group offset + slot * 1,000 + (SHA-256 of that string as a big-endian integer modulo 1,000). The separate ranges and slots make every group, batch and seed disjoint.

- Locked evaluation: group locked, batch 0, exactly 80 seeds.
- Primary calibration set: group calibration, batch 0, 80 seeds.
- Primary audit set: group audit, batch 0, 80 seeds.
- To estimate the prior rate at which the hypothesis holds, calibration and audit each use 40 batches (indices 0 through 39), including their primary set. Each batch has 80 seeds.
- Unit tests use only the test group or manual sequences.

## Hypothesis and statistics

H1: mean paired difference finish minus timed_restart > 0. If that mean is zero or negative, H1 is FAILED. The reference single_attempt will be reported beside H1 on the same locked seeds; one hand-written duration/failure model; says nothing about real coding agents.

For each seed, the paired difference is finish success minus timed_restart success, where success is 1 and failure is 0. Report the exact success rate of each arm and the counts of seeds on which finish wins, ties or loses.

The sample variance of the per-seed paired differences divides the sum of squared deviations from their mean by 79. The variance of the mean divides that sample variance by 80. Both variances are reported as exact fractions. The standard error is the square root of the variance of the mean, that is, the sample standard deviation of per-seed paired differences divided by sqrt(80). It is reported only as a decimal with 6 places, computed through decimal.Decimal with 50 digits of precision. The standard error does not affect the decision.

The locked evaluation runs once. Recomputation by the finishing and consistency tools only confirms that the recorded output is reproducible. No parameter, seed or cutoff changes after the locked run.

## Prior estimates

Measured before locking, without changing the parameters:

- primary block for calibration: H1 HELD: finish 4/5, timed_restart 63/80, mean paired difference finish − timed_restart 1/80 (SE 0.051845); reference single_attempt success 11/20; one hand-written duration/failure model; says nothing about real coding agents
- calibration, 40 disjoint batches of 80: prior H1 HELD rate 33/40 = 33/40; mean paired difference 89/1600; mean finish 1313/1600; mean timed_restart 153/200; reference single_attempt success 1953/3200; one hand-written duration/failure model; says nothing about real coding agents
- primary block for audit: H1 HELD: finish 17/20, timed_restart 57/80, mean paired difference finish − timed_restart 11/80 (SE 0.058309); reference single_attempt success 53/80; one hand-written duration/failure model; says nothing about real coding agents
- audit, 40 disjoint batches of 80: prior H1 HELD rate 34/40 = 17/20; mean paired difference 243/3200; mean finish 681/800; mean timed_restart 2481/3200; reference single_attempt success 16/25; one hand-written duration/failure model; says nothing about real coding agents

## Sanity checks

Separate from H1: deterministic replay; two separate copies of finish differ by exactly zero; total time used never exceeds 8 in any arm; an abandoned attempt never succeeds; manual sequences give the expected outcome in each arm; both arms read the same attempt sequence. A failed sanity check is reported as FAILED.

## Commit discipline

Commit 1 contains this preregistration, the code and the unit tests. It must be pushed and confirmed with git ls-remote before any locked seed is simulated. The locked output records commit 1 and the recorded ls-remote output. Commit 2 adds only results and the day README row.

The run command writes to a separate output folder. finalize.py then copies those files into this folder, creates or extends the day README, and writes the checksum file for every other file in this folder. The day README is not included in that checksum file. commit_order_check.py pins the digest of this document.

## Disclosure

R first ran an unpaired version, then paired; R ran 2–20 episodes per seed as sensitivity checks; R tried two other toys first; R's development result was finish 0.7875, restart 0.7250, diff 0.0625 (SE 0.0650). This is a fresh-seed run of R's design, not an independent test.
