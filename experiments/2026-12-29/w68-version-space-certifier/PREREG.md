# PREREG: w68-version-space-certifier

Written before any demonstration draw or scoring on the planned `out` rule family.
Development and tests use regime `in` and fixture rules only.

## Source
Idea only from arXiv 2612.38138, "Learning Actions from Few Demonstrations: Evidence Sufficiency, Prediction Certification, and Representational Limits" (v1, 2026-12-23), licence CC BY 4.0. This is a clean-room stdlib toy, not a reproduction: the paper uses a different program count and demonstration count. No figure from the paper is used as a result here.

## Setup
- Contexts: 4 binary features, 16 contexts, ordered as itertools.product((0, 1), repeat=4).
- Grammar: 34 programs. 2 constants, 8 literals, 24 conjunctions of two literals on different features. All 34 have distinct truth tables.
- Oracle input: the demonstrations and one target. The grammar is fixed inside the oracle. The oracle never receives the true rule or the regime.
- CERTIFIED with the agreed output only when the version space is non-empty and every survivor gives the same output on the target. HOLD when survivors disagree, and HOLD when the version space is empty.
- Each task draws k distinct demonstration contexts, labelled by the true rule with no label noise. The targets are the other 16 - k contexts.
- Forced null (evaluation only): commit to the output of one uniformly drawn survivor. Its expected error on a target is the exact share of survivors wrong there. It is scored on disagreement targets only.

## Scored regime
- Regime: `out`.
- Family: the true rule is (a AND b) OR (c AND d), with one literal per feature, and the whole rule is negated with probability 1/2. The generator is `rule_out` in `vs_certifier.py`: a permutation of the four features, then one sign per literal, then the negation bit. No grammar program has such a truth table.
- k = 4. Tasks = 900. No mixture with in-grammar tasks.
- Locked seed formula: seed = (int(sha256("w68-version-space-certifier:" + sha256hex(PREREG.md)), 16) % 2147483647) + 1. If that equals 68001, the seed is 68002. The digest of this file is the lowercase hex SHA-256 of its bytes. The seed is computed in code from this file's bytes.
- The scored run happens once, after the commit that adds this file.

## Random draws, in words
One random.Random instance is seeded with the integer seed. For each task in order: the rule is drawn, then the demonstration contexts are drawn with rng.sample over the 16 contexts, which returns k distinct contexts with every k-subset equally likely. In regime `in`, rng.choice selects one of the 34 grammar programs, each equally likely. In regime `out`, rng.sample of the four features returns each feature once, in an order where every ordering is equally likely; each of the four literals then gets sign 0 or 1 from rng.randrange(2), independently and equally likely; then the negation bit is rng.randrange(2), equally likely. Negation bit 0 is the base polarity and bit 1 is the negated polarity.

## Hypotheses (scored on `out` only)
- H1: the correct share among certified targets is at least 3/5.
- H2: the forced null's expected wrong share on disagreement targets, minus the wrong share among certified targets, is at least 1/10.
- If fewer than 100 targets are certified, or fewer than 100 targets have disagreeing survivors, both hypotheses are INCONCLUSIVE. Otherwise each is HELD if it meets its threshold and FAILED otherwise. A FAILED result is reported as is. Thresholds are not changed after the run.
- H2 compares two disjoint target sets, certified targets and disagreement targets. Each rate has its own denominator.

## Why H1 can fail
The earlier rationale said a survivor fitted to one branch calls the other branch false, and that for a negated rule a narrow conjunction says 0 over much of the true region. That misses partial fit on negated rules. On the representative base rule (x1 AND x2) OR (x3 AND x4), grammar programs match up to 13/16 contexts over the full table. On the representative negated rule, grammar programs match up to 11/16 contexts; 8 programs reach 11/16. Both are above 3/5. These are full-table accuracies of fixed programs, not the correct share among targets certified after k = 4 demonstrations.
H1 can still fail. Of the 1820 ways to choose 4 demonstration contexts, 161 have a single demonstration label: each rule in the family has one label on 9 of the 16 contexts and the other label on 7, so the four draws all carry the 9-context label in C(9, 4) = 126 cases and all carry the 7-context label in C(7, 4) = 35 cases. A constant program then survives, and any certified output is that label, which holds on only 5/12 or 3/12 of the remaining 12 contexts. This does not prove failure, but partial fit does not guarantee that H1 reaches 3/5. No value on `out` was measured or derived before this file was written. There is no calibration on `out`.

## Why H2 can fail
With a misspecified grammar, unanimity can mark targets where every survivor misses the same omitted branch, so certified targets can be wrong as often as a guessed survivor on disagreement targets, or more often. If H1 fails, the certified wrong share is above 2/5, and H2 then needs a disagreement wrong share above 1/2.

## Report-only baselines
Both are scored on the same certified targets as H1. Neither affects the oracle output.
- Nearest demonstration copy: copy the label of a demonstration with minimal Hamming distance to the target. When several demonstrations tie for nearest, the score is the exact expected accuracy of one uniformly drawn member of that tied set.
- Most frequent demonstration label: predict the label that occurs more often among the demonstrations. When the two labels occur equally often (for example 2:2), the score is 1/2.
- The 1/2 blind guess remains the reference named for H1.

## Per-polarity figures
For regime `out`, the same counts, shares, H2 gap and both baselines are reported separately for base tasks and negated tasks. A share with an empty denominator is reported as n/a. For regime `in`, polarity is not applicable, because grammar programs have no base or negated polarity, and both polarity entries are n/a.

## Scope of conclusions
Conclusions are limited to this one rule shape. An H1 verdict of HELD does not show superiority over simple fitted predictors such as the two report-only baselines.

## Not hypotheses
In regime `in`, certified answers are correct by construction. An empty version space gives HOLD. No village split is used.
