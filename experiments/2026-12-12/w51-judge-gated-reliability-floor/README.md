# w51-judge-gated-reliability-floor

Track: 하네스·거버넌스. A stdlib calculator for retry-until-accept judge gates. A reported pass rate from a
loop that retries until the judge accepts is not true success. This gate corrects it with Rogan–Gladen (RG)
only when the gate's Youden J, measured at the same K on enough gold labels, clears a declared floor with
95% confidence and the correction is more precise than the gold-only mean. Otherwise it HOLDs.

Clean-room toy. The idea comes only from the abstract of NeurIPS 2026 Journal Track poster 156773 (see NOTICE).
No paper number is reproduced, and every formula here is ours.

## Run

    python3 -B reliability_floor.py fixtures/healthy_k1/case.json
    bash run_tests.sh            # unittest, corpus, mutants, demo (2 runs), sha256sum -c

Exit codes: 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY (empty stdout, exactly one stderr line
`DENY <code>: <detail>`). Severity: ESCALATE > HOLD > HEALTHY. The verdict line names the first
finding after sorting by (severity, code).

## Input (case.json, closed key set)

estimand (must be item_fixed), K (1..16), gated {accepted, n}, gold_design (random_subsample or
class_stratified), calibration {K_cal, judge_id, gold_source, calibrated_on (YYYY-MM-DD),
attested_random_or_stratified_from_gated (true/false), pairs [[gate, gold], ...]}, j_floor (example 0.5),
min_per_class (example 30), slip_tolerance (example 0.05), on_expiry (HOLD or DENY), on_unmeasured (HOLD).
TIMEOUT = 60 s with on_expiry DENY is declared, not enforced (W49/W50 convention).

Numbers are parsed as decimal strings into Fractions; exponent forms are DENY bad_threshold in a
threshold field and bad_type elsewhere; integers over 30 digits, NaN, Infinity, duplicate keys, BOM,
non-UTF-8 and nesting that raises RecursionError or OverflowError are DENY bad_json. Files over 65,536
bytes are DENY oversized (65,536 B is read). Closed DENY codes: bad_type, bad_count, bad_K, bad_label,
bad_estimand, bad_threshold, bad_on_expiry, bad_on_unmeasured, bad_json, unknown_key, missing_field,
oversized, not_object, missing_file, bad_gold_design, bad_attestation. Echoed strings and argv paths
escape every non-printing character (including newline and carriage return), so each record is one line.

## Estimand and model

Estimand item_fixed: pi is the share of true successes among the N gated items. Gold pairs are a subset
of those N items, so r and the q estimates are correlated; the variance below ignores that and is
conservative (seen 95% coverage about 0.97–0.99 in the pre-build stress runs; exact coverage is not claimed).

Clean-room model (sim.py): each item has a fixed label y; one attempt is accepted with probability Se if
y = 1 and 1 − Sp if y = 0. Sticky mixture: with probability rho all K verdicts equal the first, otherwise
they are i.i.d. Cap-K gate: q1 = rho·Se + (1 − rho)(1 − (1 − Se)^K), q0 = rho(1 − Sp) + (1 − rho)(1 − Sp^K).
The all-K retry rule (accept only if every attempt is accepted) uses Se^K and (1 − Sp)^K instead.
Invariant: sign(J_K) = sign(Se + Sp − 1) at every K. J_K can fall with K (Se 0.95, Sp 0.3: 0.250000,
0.087500, 0.026875) or rise (Se 0.3, Sp 1.0: 0.300000, 0.510000, 0.657000). Extrapolating K = 1
calibration as if retries were independent (the iid baseline) fails under sticky retries: RG 0.373187
against pi 0.600000. The gate never extrapolates: K_cal ≠ K in either direction is HOLD.

## What is computed (exact Fractions)

r = accepted / n; q1_hat, q0_hat from the gold pairs; J_hat = q1_hat − q0_hat.
Intervals use the Agresti–Coull adjusted variance p~(1 − p~)/(n + z²) with p~ = (x + z²/2)/(n + z²),
z² = 3.8416. Wald is not used (zero width at q = 0 or 1). Clopper–Pearson was not chosen: exactness is
not needed here and a stdlib incomplete-beta is slow. Every comparison against a bound is done on squared
Fractions, so no float sqrt decides a verdict; floats appear only when printing a standard error or interval.

RG: pi_hat = (r − q0_hat)/J_hat, delta-method variance [V(r) + (1 − pi)²V(q0) + pi²V(q1)]/J² (pi clipped
to [0, 1] inside the variance only). RG is reported only when classes are large enough, K_cal = K,
J lower 95% bound ≥ j_floor, and SE_RG < SE_gold (SE_gold = adjusted SE of a gold-only mean of n_gold labels).

Fallbacks under random_subsample: the gold-only mean y_bar and a power-tuned estimate
theta = y_bar + lambda·(r − f_bar), lambda = clip(cov(f, y) / ((1 + n/N)·var(f)), 0, 1)
(lambda formula: our reconstruction, UNVERIFIED against arXiv 2311.01453; lambda = 0 when var(f) = 0).
Classic PPI (lambda = 1) is printed only as a labelled comparison. We do not claim that this estimate
beats RG in general. Under class_stratified the gold-only mean and both PPI lines print n/a and are never
used.

## Findings (independent flags) and verdict

| Code | Severity | Fires when |
|---|---|---|
| gold_class_empty | HOLD | n1 = 0 or n0 = 0 (an empty class is never read as q = 0; no J is computed) |
| gold_too_small | HOLD | 0 < n_class < min_per_class for either class (n_class ≥ min is sufficient) |
| calibration_not_at_gate_K | HOLD | K_cal ≠ K |
| calibration_unattested | HOLD | attestation is false (on_unmeasured path) |
| uninformative_gate | HOLD | J_hat = 0 exactly (no division) |
| inverted_gate | ESCALATE | J upper 95% bound < 0 |
| j_sign_unresolved | HOLD | J_hat < 0 but upper bound ≥ 0 |
| below_reliability_floor | HOLD | J_hat > 0 and J lower 95% bound < j_floor |
| rg_not_more_precise | HOLD | RG eligible by J but SE_RG ≥ SE_gold |
| clipped_estimate | HOLD | raw RG (reported) or raw tuned PPI outside [0, 1]; raw (6 dp and exact) and clipped values print |
| no_unbiased_fallback | HOLD | class_stratified gold and RG not reported |
| reported_rate_biased | ESCALATE | RG reported and \|r − pi_hat\| − z·SE > tol (sign printed: inflated or deflated) |
| gold_mean_disagrees | HOLD | RG not reported, random design, and \|r − y_bar\| − z·SE_gold > tol |
| slip_inconclusive | HOLD | neither \|d\| + z·SE ≤ tol nor \|d\| − z·SE > tol |

HEALTHY only when no finding fires: RG reported and not clipped, J lower bound ≥ j_floor, attested,
K_cal = K, classes sufficient and \|r − pi_hat\| + z·SE ≤ slip_tolerance.
Co-firing: below_reliability_floor (or any reason that suppresses RG) leaves only gold-based numbers, and the
slip test then runs on the gold-only mean, so below_reliability_floor + slip_inconclusive or
+ gold_mean_disagrees is common. With class_stratified gold and RG suppressed there is no slip test.

The exact floor comparison: J lower bound = J_hat − 1.96·sqrt(V) is never exactly a decimal floor for
integer counts, so the strictness of the reliability floor cannot be tested at equality; the class-count
floor (min − 1, min, min + 1 per class) carries the strict-vs-inclusive test.

## Output records (stdout, fixed order, one per line)

case, calibration, thresholds, gated, gold, gate (or n/a), J (or n/a), gold_mean (or n/a), ppi_tuned (or
n/a), ppi_classic (or n/a), rg (or suppressed with reason), slip (or n/a), then one finding line each, then
verdict. Ratios print at 6 dp (half-even, once, at print time; no -0.000000) with the unit named; J, the
floor and clipped values also print as exact fractions.

## Files

reliability_floor.py (gate), oracle.py (independent: 2^K enumeration and a from-scratch reason table),
sim.py (simulator), corpus.py (random.Random(5151), 3,200 regimes), make_fixtures.py, fixtures/ (35 cases incl. the 65,536 B
boundary, 46 DENY cases, INDEX.tsv), mutants.py (20 mutants and 3 self-checks), demo.py and transcript.md, test_*.py,
run_tests.sh and test_output.txt, SHA256SUMS, NOTICE.

## What this does not claim

It reproduces no paper number and none of the authors' formulas, does not implement the authors' PPI++
or drift detector, cannot detect calibration shift, and runs no model or judge. Applying it to a real
village loop needs a gold-labelled sample of that loop's own outputs at its real K.
