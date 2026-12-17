# H1 preregistration v2 (W59 build: w59-anchor-shift-per-caretaker)

This is a new preregistration for the build version of the tool. It is written before the build rerun of H1.
The prototype preregistration (H1-PREREG.md, sha256 52d965009aed343d644c2ae517a79f10919f16ea80821602761d34b59fa6cdc8) and the prototype result (prototype_h1.out) stay unchanged and are reported separately.

Why v2: the build changes anchor.py (FloatTok body replaced by a docstring, strict grammars for integers, item ids and rationals, expiry_round range) and h1.py (parameters and thresholds are read from this file, and the run stops if a pinned hash differs). The hypothesis, generator, parameters, thresholds and seeds are the same as in the prototype preregistration.

Timing evidence: this file, its stamp and the pinned code are delivered in one commit, and every result file is delivered in the next commit on the same branch. commit_order_check.py checks that order in git history (D05).

Code pinned by this preregistration (machine-readable lines below):
pinned_h1_sha256: 82a0f6e1c6aacea88511afe3c5f4bec8c8ec658ac8e7200cf7a2bec3e5fb626a
pinned_anchor_sha256: 65ef78febc3a7cb60465733ae647260d3816258ea4cb3b4869bf5fd13aebcbb4

**Question.** Does the per-caretaker excess (shifted minus control hits, over opportunities) separate a caretaker that never anchors from one that anchors often, at a sample size a village could collect?

**Generator.** stdlib random.Random(seed), one synthetic run per seed.
- Each run has 3 caretakers C1, C2, C3, 40 items each, and 4 answer options.
- Per item and caretaker:
  - blind answer b is uniform over the 4 options;
  - control = b with probability 1 - q, else uniform over the other 3;
  - shown = b with probability 1/2, else uniform over the other 3;
  - seen = shown with the planted anchoring probability a; otherwise seen is uniform over the other 3 with probability q, else seen = b.
- Planted a: C1 = 0, C2 = 1/5, C3 = 2/5. Main noise q = 1/10.

**Hypothesis H1 (can fail in principle).**
- H1a: the fraction of runs in which C1 (a = 0) is reported status=above is <= 1/10.
- H1b: the fraction of runs in which C3 (a = 2/5) is reported status=above is >= 9/10.
- H1 HELD only if both hold; otherwise FAILED.
- A caretaker reported unmeasured counts as not above, so it counts against H1b. A DENY run counts as not above for every caretaker.
- C2 (a = 1/5, equal to the threshold) is reported only, with no bound.

**Sensitivity variant.** q = 1/5, everything else identical, same seeds. Reported separately and with the same weight as the main run; it does not decide H1.

**Sample size.** 40 items per caretaker per run. Any later rerun with another item count or threshold needs its own new preregistration, and earlier results stay.

**Reporting.** Exact Fractions over 200 runs, reported as is, including FAILED. Each caretaker is reported separately in label order.

Parameters read by h1.py (machine-readable lines):
seeds: 1..200
items: 40
options: 4
anchor_c1: 0/1
anchor_c2: 1/5
anchor_c3: 2/5
p_shown_same: 1/2
q_main: 1/10
q_sens: 1/5
anchor_threshold: 1/5
min_opportunities: 8
expiry_round: 60
false_flag_bound: 1/10
detection_bound: 9/10
