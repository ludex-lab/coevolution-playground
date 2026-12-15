# w53-test-driven-selector

Track: 하네스·거버넌스 (Lab Dig 2, Wave53). A clean-room, pure Python 3 stdlib toy with exact `Fraction` arithmetic.
Idea source: "A Theoretical Analysis of Test-Driven Code Generation", arXiv 2602.06098 (CC BY 4.0),
NeurIPS 2026 poster 149483, a spotlight (per arXiv Comments). The authors' IBM repository
(Apache-2.0) is cited read-only; zero code was copied from it. See `NOTICE`.

## What it does

`python3 -B tds.py select|snr|ambiguity <input.json>`

1. `select` (schema `w53-select/1`): scores each generated candidate by fuzzy functional similarity
   (soft, Def 3.1 with s = 1: mean over suites of the per-suite agreement fraction, never a pooled test count)
   and by functional equivalence (hard, s = infinity), both averaged over all n candidates including the
   candidate itself. Winners are picked per behaviour class (candidates with identical flattened outputs);
   ties inside a class go to the first member in input order (ids are never sorted).
   - HEALTHY iff m >= 2, exactly one soft-top class, exactly one hard-top class, hard is informative, and
     the soft-top class equals the hard-top class.
   - HOLD reasons: `single_suite` (m = 1, cannot establish strict SNR gain), `tie_at_top` (soft tie
     between >= 2 distinct classes), `hard_tie_at_top`, `hard_uninformative` (no two candidates agree on
     every test), `all_equivalent`, `estimators_disagree` (soft and hard top classes differ; App. C.9:
     higher SNR does not imply better selection; both winners are printed).
   - Fields: `top_class_size=<k>`, `tie_at_top=<first member id of each tied class, input order | none>`,
     `reasons=<sorted list | none>`, soft and hard winners, scores, `soft_scores`, `hard_scores`.
2. `snr` (schema `w53-snr/1`): for a per-suite score law `z_dist` and m suites prints mu, Var(Z), p1,
   soft SNR = m mu^2 / Var(Z), hard SNR = p1^m / (1 - p1^m), their ratio, the Thm 3.10 bound and m^2, exactly.
   - HEALTHY iff 0 < mu < 1, p1 > 0, ratio > 1 and ratio >= bound >= m^2. At m = 1 this holds only for
     non-binary Z (fixture `snr/m1_nonbinary_healthy`); binary Z gives ratio 1 -> HOLD `no_strict_gain`.
   - HOLD: `mu_out_of_range`, `hard_snr_zero` (p1 = 0, `ratio=undefined`), `no_strict_gain`.
   - ESCALATE: `claim_mismatch` (also when `claimed_ratio` is given but the ratio is undefined),
     `invariant_violated` (unreachable from the CLI; exercised only by function-level injection in tests).
3. `ambiguity` (schema `w53-ambiguity/1`): delta_hat = 1 - (equivalent unordered distinct pairs) / C(w, 2)
   over a window (no self pairs). HEALTHY iff converged and delta_hat <= threshold; HOLD `not_converged`;
   ESCALATE `clarify_spec` above the threshold. Caveat always printed:
   `equivalence_on_observed_tests_only` (finite tests can only merge classes, so delta_hat is biased low).

Exit codes: `0` HEALTHY, `1` HOLD or ESCALATE (first stdout token), `2` DENY with empty stdout and exactly
one stderr line `DENY <code>: <fixed detail>`. Output: verdict line, then sorted `key=value` lines.
Rationals above 13,000 bits print as `huge:<bits>b/<bits>b` (13,000 bits print in full, 13,001 bits print as
`huge:`; fixtures `caps/huge_13000_bits` and `caps/huge_13001_bits`); verdicts stay exact. on_unmeasured: HOLD.

## Input rules

- Rationals: strings matching `re.fullmatch(r"-?(0|[1-9][0-9]{0,29})(/[1-9][0-9]{0,29})?", s)`, ASCII only, and
  not `-0`. `nan` / `inf` / `infinity` words (any case or sign) -> `non_finite` first; other bad shapes ->
  `bad_number`; a well-formed string with more than 30 digits in a part -> `over_cap`. `Fraction` is built
  only from validated integers, never from the raw string. JSON floats anywhere -> `bad_type`.
- Ids: `re.fullmatch(r"[A-Za-z0-9._-]{1,32}", s)` -> otherwise `bad_id`; stdout echoes validated ids only.
- Caps (checked before arithmetic, cap and cap+1 fixtures each): candidates <= 64, window <= 64, suites
  <= 1000 for `snr` and <= 64 for `select`/`ambiguity`, tests per suite <= 16, z_dist entries <= 64,
  output strings <= 64 chars, 30 digits per numerator and denominator. Input read is at most 65,537 bytes;
  more than 65,536 -> `input_too_large`. Nesting depth > 6 outside strings -> `too_deep` (schemas use 5);
  the depth scan is one linear sweep that tracks string and escape state (65 KB of unclosed escaped quotes
  end in `bad_json` well under 1 s). No wall-clock timeout exists.
- `snr` bit budget (`over_cap`): `m * max(bits(numerator of mu), bits(denominator of mu)) <= 2^18 = 262,144`,
  checked once from the validated inputs before any power is built (fixtures `caps/snr_bits_262144` at the cap,
  `caps/snr_bits_262145` one over, `latency/snr_m1000_63_primes` with 63 distinct 30-digit prime denominators at
  m = 1000). Because it needs validated rationals it is evaluated after `bad_probability`, as the last DENY stage.

## Closed DENY set (23 codes) and first-failure order

`bad_usage` (argc or subcommand) -> `unreadable_file` -> `input_too_large` -> `bom_rejected` -> `bad_utf8` ->
`too_deep` -> `bad_json` (with `non_finite` from parse_constant and `duplicate_key` from the pairs hook, in
parse order; `ValueError` such as > 4300-digit ints -> `bad_json`) -> `bad_schema` -> `unknown_key` ->
`missing_field` -> `bad_type` -> `bad_number` -> `bad_id` -> `bad_on_unmeasured` -> `over_cap` ->
`empty_input` -> `insufficient_candidates` -> `empty_suite` -> `dim_mismatch` -> `duplicate_id` ->
`bad_probability` (p <= 0, sum p != 1, z outside [0, 1], repeated z, threshold outside (0, 1), m < 1) ->
`over_cap` for the snr bit budget only.
Every code has exactly one `fixtures/deny/<code>.json` case (for `unreadable_file` that path is a directory);
`fixtures/precedence/` pins the collisions. There is no catch-all handler: internal bugs surface.

## Files and checks

`tds.py` CLI · `oracle.py` independent exact oracle (shares no code) · `test_tds.py` golden cases, DENY
1-to-1 observability, grammar, injection, hashed banned-stem hygiene · `test_oracle.py` O1 (600 seeded SNR
laws vs exact enumeration), O2 (1400 seeded tensors incl. equal-class ties, unequal suite sizes, all-identical
candidates vs a pairwise oracle), O3 (empirical toy SNR), O4 (collision expectation), break-oracle-alone and
break-gate-alone self-checks · `mutants.py` 53 source mutants (float scores, float delta_hat, `<` vs `<=`,
tie by last position or id sort, candidate-level ties, pooled mean, naive `Fraction(str)`, every cap off by
one in both directions, the snr bit budget and the `huge:` threshold off by one, the depth scanner without
string or escape state, self pairs, BOM stripped, bool as int, and more) with an unmutated control and an
absent-anchor RUNNER_ERROR probe · `check.py` · `demo.py` / `transcript.md` · `fixtures/` with `cases.json`.

`bash run_tests.sh` output is byte-equal to `test_output.txt`; `sha256sum -c SHA256SUMS` covers every file.

## Does NOT claim

- Not a code-correctness judge; it executes no code, calls no model, and uses no network.
- It reproduces none of the paper's benchmark numbers and makes no LLM benchmark accuracy claims.
- Higher SNR is not shown to select correct code more often (App. C.9 reports the opposite tendency for rank
  correlation); SNR dominance is shown only inside the toy's i.i.d. suite model.
- delta_hat is a collision-rate proxy, not the true irreducible regret; no Thompson-sampling or regret simulation.
- Anything outside the toy (real code, real tests, model calibration) is unmeasured -> HOLD.
