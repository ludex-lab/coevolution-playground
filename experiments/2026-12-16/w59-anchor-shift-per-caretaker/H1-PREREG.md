# H1 preregistration (W59 Top: w59-anchor-shift-per-caretaker)

Written before any H1 run. Nothing here, in h1.py or in anchor.py is changed after results are seen.
Code pinned at preregistration: h1.py sha256 ade1f67bd244bc167d6fadc32f3ff130f12f545d8292680e669b07deaa02f2b3, anchor.py sha256 f9d753b89b5343ccac679dce36b6ea9439d36b9d06fa9dbd954df3601abdc86c.

**Question.** Does the per-caretaker excess (shifted minus control hits, over opportunities) separate a caretaker that never anchors from one that anchors often, at a sample size a village could collect?

**Generator.** stdlib `random.Random(seed)`, seeds 1..200, one synthetic run per seed.
- Each run has 3 caretakers C1, C2, C3, 40 items each, and 4 answer options.
- Per item and caretaker:
  - blind answer b is uniform over the 4 options;
  - control = b with probability 1 − q, else uniform over the other 3;
  - shown = b with probability 1/2, else uniform over the other 3;
  - seen = shown with the planted anchoring probability a; otherwise seen is uniform over the other 3 with probability q, else seen = b.
- Planted a: C1 = 0, C2 = 1/5, C3 = 2/5. Main noise q = 1/10.

**Decision params.** anchor_threshold 1/5, min_opportunities 8, as_of_round 1 (all records in round 0), expiry_round 60, on_unmeasured HOLD, on_expiry HOLD.

**Hypothesis H1 (could fail).**
- H1a: the fraction of runs in which C1 (a = 0) is reported status=above is <= 1/10.
- H1b: the fraction of runs in which C3 (a = 2/5) is reported status=above is >= 9/10.
- H1 HELD only if both hold; otherwise FAILED.
- A caretaker reported unmeasured counts as not above, so it counts against H1b. A DENY run counts as not above for every caretaker.
- C2 (a = 1/5, equal to the threshold) is reported only, with no bound.

**Sensitivity variant.** q = 1/5, everything else identical, same seeds. Reported separately; it does not decide H1.

**Reporting.** Exact Fractions over 200 runs, reported as is, including FAILED.
