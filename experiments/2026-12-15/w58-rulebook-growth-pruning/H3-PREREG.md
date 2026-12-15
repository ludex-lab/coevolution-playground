# H3 preregistration (W58 R3)

Written before any R3 H3 run. Nothing here is changed after results are seen.

**Hypothesis H3.** On a synthetic normal-village grid, the false-ESCALATE rate is <= 1/10. "False" means any ESCALATE verdict on a normal-village run. A DENY would also count as a failure.

**Sample.** n = 200, seeds 1..200, one run per seed, generator `random.Random(seed)` (stdlib).

**Normal village generator (independent of the decision rule).** Retirements are random and ignore cite history, so the generator does not know the retire_review, dead-share or monotone rules.
- Weeks 0..11 (12 weeks); as_of_week = 12; caretakers C1, C2, C3.
- Week 0: INIT = 6 rules added, caretakers round robin. Each is cited with probability p_cite.
- Weeks 1..11, in this order:
  1. Each active rule is cited with probability p_cite = 3/5 (0.6). The caretaker is drawn uniformly from C1..C3.
  2. One new rule is added with probability p_add = 1/2.
  3. Each active rule is retired with probability p_retire = 1/10, at random, whatever its cite history.
- No amend events. Rule ids are v1, v2, ...

**Decision-rule params.** dead_weeks = 2, dead_threshold = 1/3, monotone_k = 3, sunset = off, expiry_week = 60, on_unmeasured = HOLD, on_expiry = HOLD.

**Sensitivity variant.** p_cite = 1/2, everything else identical, same seeds 1..200. It is reported separately and does not decide H3.

**Reporting.** The exact Fraction of false ESCALATEs over 200, and HELD if <= 1/10, else FAILED.
