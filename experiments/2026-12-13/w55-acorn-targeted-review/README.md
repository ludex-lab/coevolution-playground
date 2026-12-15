# w55-acorn-targeted-review

Track: 하네스·거버넌스 (verification and evaluation). A stdlib-only, exact-fraction targeted review gate under Naru caps.

A daily human review budget (`budget` 1..5, at most `ring_cap` 1..3 reviews per ring) is spent on the items whose label is expected to most change a downstream threshold decision. The decision-targeted policy `target_vr` is compared with five baselines, and the gate returns HEALTHY / HOLD / ESCALATE. Every verdict is decided with `fractions.Fraction`; no float takes part in any comparison.

## Source and attribution

- Seed paper: "Targeted Review for AI-Assisted Biodiversity Surveys: Active Continuous-Score Occupancy Modeling" (Haucke, Harrell, Kay, Clapp, Beery), arXiv 2609.25657 (https://arxiv.org/abs/2609.25657), licence CC BY 4.0. NeurIPS 2026 oral 181156 / poster 155443, both labelled "Best Paper" on the conference pages.
- Name: "ACORN" appears in the arXiv abstract and body text (and in the repo README title); it is absent from the arXiv `citation_title` metadata field.
- Author code: https://github.com/timmh/acorn, MIT licence. It was read as a citation only (licence, README, file listing). Nothing was cloned, installed or run. This folder is a clean-room reimplementation from the paper's equations: zero copied code.
- Does not claim: no species, dataset, agreement curve, regret value or review fraction from the paper is reproduced. Every number below comes from this toy.

## Surrogate flag (S1)

`target_vr` is a quadratic targeted gain (EIG surrogate) for phi = 1[theta > tau]: Var_f(P(phi | D, f)) = h(1-h) - E_f[h_f(1-h_f)], with h = P(theta > tau | D). `theta_vr` is the same quadratic gain for theta (law of total variance). Neither is a Shannon entropy gain and they are not order-equivalent to one: on the 300-cohort corpus the first pick of exact `target_vr` differs from a float Shannon computation in 123/300 cohorts, and `theta_vr` in 61/300 (diagnostic only). The paper's own criterion is Target EIG; this toy only shares its structure.

## Model (toy, not the paper)

- One cohort rate theta on a finite grid (2..21 rational points, strictly ascending, in [0, 1], at least one point strictly inside (0, 1), lcm of reduced denominators <= 100), with a rational prior (every entry > 0, sum exactly 1).
- Score bins with l1 = P(bin | present) and l0 = P(bin | absent), each column summing to 1, all entries in (0, 1]. Bins must be listed with strictly increasing exact l1/l0 (else `domain_error`), so `max_score` (last listed bin) is the bin with the highest likelihood ratio.
- Item factor at grid point g: unreviewed g*l1 + (1-g)*l0; reviewed present g*l1; reviewed absent (1-g)*l0. q(g) = P(present | g, bin) = g*l1 / (g*l1 + (1-g)*l0).
- Policies: `target_vr`, `theta_vr`, `max_score`, `uncertain` (min |P(present) - 1/2|), `random_lcg`, `first_k`. Ties: best key, then lowest item index (an exact mirror-symmetric tie between two different bins goes to the lower index; fixtures `ringcap/mirror_tie_*`).
- `random_lcg`: x <- (1103515245*x + 12345) mod 2^31, starting from x = seed; the key of item k is the (k+1)-th draw, so the first key is LCG(seed). Items are ordered by (key, index). Fixtures cover seeds 0, 7 and 2^31 - 1.
- `ring_cap` counts only reviews spent in this run. Items already reviewed in the input do not use up today's per-ring cap (fixtures `ringcap/pre_reviewed_*`).
- `on_unmeasured` has no mechanism of its own here: it is a required constant and must be `HOLD`; an undecided gate is always HOLD, never HEALTHY.

Gate, with hi = P(theta > tau | D): hi >= 1 - alpha gives ESCALATE `rate_above_threshold`; hi <= alpha gives HEALTHY `rate_at_or_below_threshold`; otherwise HOLD with reason `budget_exhausted`, `ring_caps_or_pool_exhausted` (simulate) or `undecided` (rank). There is no other HOLD reason. Both boundaries are exact: fixtures `boundary/hi_eq_one_minus_alpha.json` (alpha 1/3, mass 2/3, ESCALATE) and `boundary/hi_eq_alpha.json` (HEALTHY); a float gate would return HOLD at hi = 2/3, alpha = 1/3.

`target_vr` and `theta_vr` stop early when their best exact gain is 0. That only happens once the gate is already decided (an undecided state gives every eligible item a gain > 0), so it never produces a HOLD reason.

## simulate and rank

`simulate` runs all six policies. Each reveals `truth` one review at a time and stops when the budget, ring caps or pool run out, or, when `stop_on_decision` is true, as soon as the gate leaves HOLD. The verdict of a run is its final state after the stop rule. With `stop_on_decision` false every review is spent, so a state that was decided can end as HOLD again (`stop/revert_true.json` vs `stop/revert_to_hold_false.json`), and review counts can differ by policy even when everything is decided from the start (`stop/decided_from_start.json`: 0 / 2 / 5 / 5 / 5 / 5 reviews for target_vr, theta_vr, max_score, uncertain, random_lcg, first_k).

Top line (D10): target_vr's verdict, except ESCALATE `policies_disagree` when target_vr decided and another policy reached the opposite decision; HOLD with target_vr's reason when target_vr is HOLD. Fixtures: `scenarios/policies_disagree_witness.json`, HOLD-top `scenarios/hold_top_A_budget1.json` (scenario A with budget 1), decided-top `scenarios/scen_A_beats_baselines.json`.

`rank` is a static greedy top-K plan for today (K = budget, at most ring_cap per ring); labels are not revealed and keys come from the current posterior.

## Output grammar

Fractions are printed reduced: `n` when the denominator is 1, else `n/d` (RAT = `0|[1-9][0-9]*` optionally followed by `/[1-9][0-9]*`). Integer-valued outputs such as `p_above=1`, `p_above=0` and `target_gain=0` are covered by fixtures.

- simulate line 1: `<VERDICT> <reason>`
- simulate lines 2..7: `<policy> verdict=<VERDICT> reason=<reason> reviews=<int> p_above=<RAT> mean=<RAT> var=<RAT>`
- rank line 1: `<VERDICT> <reason>`; line 2: `p_above=<RAT>`
- rank plan lines: `review <id> ring=<ring> <field>=<value>` with field `target_gain` (target_vr), `theta_gain` (theta_vr), `score_bin` (max_score, bin id), `distance_to_half` (uncertain, >= 0), `lcg_key` (random_lcg), `position` (first_k, item index).

Exit codes: 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY. A DENY has empty stdout and exactly one ASCII stderr line `DENY <code>: <fixed detail>`; the detail is the fixed template below and never echoes input text (fixtures `echo/*` use keys with newline, U+2028, ESC and a lone surrogate).

## DENY precedence

The first failing row wins, in this order (equal to `PRECEDENCE` in the code; a unit test checks it). Within the parse row, the first parser event wins (a NaN literal fires when read, a duplicate key when its object closes). Schema checks walk the top-level keys in schema order and list elements in index order, so a `bad_id` earlier in the walk wins over a later `bad_rational`, and a `bad_enum` on item 0 wins over an `unknown_ref` on item 1. A top-level non-object is `bad_schema`. Paths that are not regular files (FIFO, directory, /dev/zero, a link to it) are rejected via `os.stat` and `S_ISREG` before any open. One fixture per adjacent pair lives in `fixtures/pairs/`.

| # | code | detail |
|---|---|---|
| 1 | `bad_argv` | usage: targeted_review.py rank or simulate FILE |
| 2 | `io_error` | path is not a readable regular file |
| 3 | `input_too_large` | input exceeds 65536 bytes |
| 4 | `bom_rejected` | input starts with a UTF-8 BOM |
| 5 | `bad_utf8` | input is not strict UTF-8 |
| 6 | `too_deep` | nesting depth exceeds 6 |
| 7 | `non_finite` | NaN or Infinity literal |
| 8 | `duplicate_key` | an object repeats a key |
| 9 | `bad_json` | input is not valid JSON |
| 10 | `bad_schema` | top level is not an object with the expected schema |
| 11 | `unknown_key` | an object has a key outside the schema |
| 12 | `missing_field` | an object lacks a required key |
| 13 | `bad_type` | a value has the wrong JSON type |
| 14 | `bad_rational` | a rational string fails the grammar |
| 15 | `bad_id` | an id string fails the grammar |
| 16 | `empty_input` | items list is empty |
| 17 | `insufficient_candidates` | fewer than 2 items |
| 18 | `count_cap` | a size or integer is outside its cap |
| 19 | `duplicate_id` | an id is used twice |
| 20 | `unknown_ref` | an item refers to an undefined bin |
| 21 | `bad_enum` | a value is outside its enum |
| 22 | `bad_on_unmeasured` | on_unmeasured must be HOLD |
| 23 | `domain_error` | values are outside the model domain |
| 24 | `bit_budget_exceeded` | exact arithmetic exceeds the bit budget |

## Arithmetic and bit budget

Every intermediate (q, per-point factors, weights, the normalization sum, posteriors, conditional means, squared deviations, gains, p_above, mean, var) is checked against BIT_BUDGET = 8192 bits. The measured worst case is 2,505 bits (hill-climbed corner, now `scenarios/worst_2505_bits.json`; this engine's wider tracking reads 2,506 on it), so the headroom is about 3.27x. This is an empirical bound, not a proof. Before the caps were tightened to items <= 24 and grid lcm <= 100, a 21-point prime-denominator grid reached about 56,000 bits.

Corrected invariants (unit tests): the posterior sums to 1 with every entry >= 0 and the unnormalized mass is > 0 in every reachable state; gains are >= 0; items sharing a bin have identical gains; in an undecided state every eligible gain is > 0; an l1 = l0 bin is not zero (fixture `gain/flat_bin_target_196_3025.json`: target gain 196/3025, theta gain 1/25).

## Pinned scenarios (grid 0..1 step 1/10, flat prior, tau 3/10, alpha 1/10, budget 5)

| scenario | top line | target_vr | max_score | random_lcg |
|---|---|---|---|---|
| A (ring_cap 3, stop) | ESCALATE rate_above_threshold | ESCALATE in 2 | HOLD after 5 | HOLD after 5 |
| B (stop false) | ESCALATE rate_above_threshold | ESCALATE, var ~0.0278 | ESCALATE | HOLD |
| C (A with ring_cap 1) | ESCALATE rate_above_threshold | ESCALATE in 2 | HOLD after 3 (ring caps) | HOLD after 3 |

In A, theta_vr, uncertain and first_k also decide, so A shows only a win over the two named baselines. In B, target_vr settles the threshold question but leaves a larger rate variance (0.0278) than theta_vr (0.0268), which stays HOLD.

## Corpus (random.Random(5555), 300 cohorts, n in {9, 12}, budget 5, ring_cap 3)

| policy | decided | reviews when decided | wrong side | mean final Var[theta] |
|---|---|---|---|---|
| target_vr | 152/300 | 251 | 10 | 0.020657 |
| theta_vr | 142/300 | 250 | 9 | 0.020299 |
| max_score | 155/300 | 262 | 10 | 0.020824 |
| uncertain | 142/300 | 250 | 8 | 0.020357 |
| random_lcg | 144/300 | 275 | 12 | 0.022312 |
| first_k | 149/300 | 300 | 16 | 0.022498 |

target_vr is not uniformly better: max_score decides slightly more cohorts and theta_vr leaves the lowest variance, in line with the paper's remark that max-score catches up at larger budgets.

## Files

- `targeted_review.py`: CLI and engine (`python3 -B targeted_review.py rank|simulate FILE`).
- `oracle.py`: independent integer-only oracle (integer pairs, covariance identity cov^2 / (p1 p0)); shares no code with the engine.
- `test_targeted_review.py`: unit tests, including the oracle cross-check on 300 seeded cohorts, every valid fixture and a Naru sweep (scenarios A and B x budget 1..5 x ring_cap 1..3 x stop true/false).
- `mutants.py`: 26 mutants (20 design mutants plus grid-interior rule off, stderr echo on, S_ISREG off, strict ratio check made non-strict, LCG first draw moved, and the HEALTHY-side gate comparison made strict), an unmutated control that must survive and an absent-anchor probe that must report RUNNER_ERROR.
- `demo.py` prints `transcript.md`; `run_tests.sh` runs everything and its output is `test_output.txt`; `SHA256SUMS` covers every other file.
- `fixtures/EXPECTED.json`: exact exit code, stdout and stderr for every fixture.

Run: `bash run_tests.sh` (stdlib only, no network, no bytecode files).
