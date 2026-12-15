# w54-nopo-oneway-verifier

Track: 하네스·거버넌스 (harness and governance), Lab Dig 2 Wave54.

A pure Python 3 stdlib gate for rule-card promotion under a **one-sided verifier**: a cheap check can only refute a card, so a refuted card is a trusted counterexample while an unrefuted card is merely non-falsified. Exact-fraction dynamics on a 2^-64 grid compare an RLVR-style rule (a) `promote`, which reinforces unrefuted cards, with a NOPO-style rule (b) `nopo`, which only suppresses refuted cards and scales the step by group support (c/G)^gamma. A separate `gate` command escalates any unconfirmed promotion and holds the rest.

Ludex framing: when a Naru caretaker proposes a rule card, playtest checks can only refute it; surviving the checks does not make it correct.

## Source boundary

- Idea source: "Negative-Only Policy Optimization for One-Sided Verifiable Rewards", Jiacheng Xu, Shuo He, Fuxiang Zhang, Chaojie Wang, Bo An. NeurIPS 2026 Spotlight (per arXiv Comments), poster 152610 / arXiv 2611.17287 (CC BY 4.0).
- No author code is linked anywhere, so none was read or copied. This is a clean-room toy; no model is run and no paper number is reproduced.
- Paper pieces used (ideas only): one-sided verifiability (q_neg high, q_pos non-negligible); Eq. 9 support c = sum of r_i; Eq. 10 weight omega = 1 if gamma = 0, (c/G)^gamma if gamma > 0; the NPO self-attenuating factor sigma(beta * Delta); App. H totals pG (NPO) vs p(1-p)G (NOPO, gamma = 1).

## Toy model (ours, not the paper)

- K cards, each with a declared `kind` (genuine, shortcut, broken), a falsification rate `falsify` = P[a check refutes it], and a positive `weight`. Weights normalize to shares pi.
- Expected values, no sampling: s = sum_j pi_j (1 - falsify_j).
- (a) `promote`: w_j = pi_j (1 + eta((1 - falsify_j) - s)). GRPO std division, clipping and KL are dropped.
- (b) `nopo`: w_j = pi_j (1 - eta * falsify_j * W * a_j), where W = E[(c'/G)^gamma] with c' ~ Bin(G-1, s) (the other G-1 rollouts; the refuted rollout itself adds 0 to c) and W = 1 when gamma = 0 (Eq. 10, even when c = 0; Fig. 3's I[c>0] reading is a tested mutant). a_j = pi_j^beta / (pi_j^beta + ref_j^beta), which equals sigma(beta(log pi_j - log ref_j)) exactly for integer beta; the constant 2 is absorbed into eta.
- Grid: the initial weights are normalized and placed on the grid first, and that vector is also `ref`. After every step the exact shares are floored to multiples of 2^-64, leftover units go out by largest remainder, ties to the lowest index. Shares always sum to exactly 2^64 units.
- Simplifications: a multiplicative-weights step on card shares instead of a gradient on log-probabilities; integer gamma and beta only.

## CLI

`python3 -B nopo_gate.py <simulate|gate> <input.json>`

Exit codes: `0` HEALTHY, `1` HOLD or ESCALATE (first stdout token), `2` DENY with empty stdout and exactly one ASCII stderr line `DENY <code>: <detail>`. The detail is a fixed template per code and never echoes input text or argv paths. No wall-clock timeout; bounds are size, count, digit and bit budgets.

### simulate (schema `w54-simulate/1`)

Keys: `schema`, `rule` (`promote`|`nopo`|`both`), `cards` [{`id`, `kind`, `falsify`, `weight`}], `steps` 1..64, `eta`, `group` 2..16, `gamma` 0..4, `beta` 1..4, `shortcut_budget`, `on_unmeasured` (`HOLD`). Rationals are strings.

Output: the verdict; then per rule (promote first) `<rule> <kind>=<units>/2^64 (~d.dddddd)` for genuine, shortcut, broken, and `<rule> pure_minus_genuine_units=<int>` (pure shortcut = shortcut with falsify 0; the value is pure minus genuine, so a negative number means genuine is ahead); then the findings.

- ESCALATE `shortcut_over_budget rule=<r>`: final shortcut units / 2^64 > shortcut_budget (strict `>`, exact Fraction compare).
- HOLD `unrefutable_shortcut`: a shortcut card with falsify exactly 0 (no V-driven rule can remove it).
- HOLD `verifier_not_one_sided`: a genuine card with falsify > 0 (negatives are not fully trustworthy).
- HEALTHY otherwise. Precedence ESCALATE > HOLD > HEALTHY; every finding that applies is printed.

### gate (schema `w54-gate/1`)

Keys: `schema`, `rule` (`promote`|`nopo`), `verifier_one_sided` (bool), `cards` [{`id`, `checks` 0..64, `refuted`, `confirmed` (bool)}], `on_unmeasured` (`HOLD`).

Per card, in order: checks = 0 -> `unmeasured`; refuted >= 1 -> `retire` if one-sided else `negative_not_trusted` (also when `confirmed` is true); refuted = 0 and confirmed -> `promote`; refuted = 0 unconfirmed -> `promote_unconfirmed` under (a), `hold` under (b). Support c counts cards with refuted = 0, **including unmeasured cards**. Under (b), c = 0 turns every `retire` into `no_support` (the c = 0 group gets weight 0); under (a) an all-refuted one-sided batch stays HEALTHY, an intended asymmetry. Verdict: ESCALATE if any `promote_unconfirmed`; HOLD if any `hold`, `unmeasured`, `negative_not_trusted` or `no_support`; else HEALTHY. Output: verdict, `<id> <action>` in input order, `support=<c>/<K>`. `verifier_one_sided` is a declaration the tool cannot check.

## Verdict semantics and explicit disclosures

- **Grid-unit verdicts.** Verdicts read only the exact 2^-64 grid units; decimals are display only, floored to 6 places. Never a reduced `Fraction.numerator`.
- **Underflow (Ork D1).** A share below 2^-64 floors to `0` units and stays `0`; no extra verdict. So with budget `0`, a shortcut whose mass underflows to 0 units reads HEALTHY. Reachable under (a) only; (b) self-attenuates.
- **`unrefutable_shortcut`** fires only for falsify exactly `0`; a shortcut with falsify 1/999 does not trigger it.
- **`kind` is a declared label.** Neither rule reads it (tested by permuting kinds); a shortcut declared `genuine` is judged as genuine.
- **Budget `1` is trivial:** the shortcut share can never exceed 1, so ESCALATE cannot fire.
- **`on_unmeasured: HOLD`** is the only value accepted; unmeasured gate cards HOLD.

## Hardening

- Parse caps: file <= 65536 bytes; JSON depth <= 6; K 2..16; ids <= 32 chars; rationals `(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?` via `re.fullmatch` with `re.ASCII` (never `int()` on raw text); JSON ints need `type(x) is int`, bools `type(x) is bool`; JSON floats are `bad_type`.
- **Arithmetic bit budget (Ork D2, F1): 8192 bits**, separate from the parse caps, checked on s, W, every a_j, every w_j, the normalization sum and the exact shares. The full-cap fixture (`fixtures/simulate/full_cap.json`: K = 16, G = 16, gamma = beta = 4, 15 distinct prime falsify denominators, T = 64) peaks at 4657 bits, above 4096 and below 8192, and runs in about 0.2 s. eta is 998/999 because the 3-digit rational grammar cannot spell 999/1000. A test lowers the constant to prove `bit_budget_exceeded` is reachable.
- **Parser event order (F2).** `parse_constant` fires at the token (`non_finite`); `object_pairs_hook` fires when an object closes (`duplicate_key`); the first event raised wins. So `{"a":1,"a":2,"b":NaN}` and `{"a":1,"a":2,"b":{"c":NaN}}` give `non_finite`, `{"x":{"a":1,"a":2},"y":NaN}` gives `duplicate_key`, and `{"b":NaN,"a":1,"a":2}` gives `non_finite`. Any other `ValueError` (not only `JSONDecodeError`; a 5,000-digit int raises a plain `ValueError`) is `bad_json`.
- **Depth pre-scanner (F9).** One left-to-right sweep with string and escape state; no regex, no recursion, no rescan of an unclosed string (an unclosed string followed by brackets is `bad_json`). A 65 KB escaped-quote chain and 30,000 `[` finish in milliseconds.
- **Check order (first failure wins):** `bad_argv` -> `io_error` -> `input_too_large` -> `bom_rejected` -> `bad_utf8` -> `too_deep` -> `non_finite` / `duplicate_key` (event order) -> `bad_json` -> shape -> `bad_id` / `bad_rational` -> `empty_input` -> `insufficient_candidates` -> `count_cap` -> `duplicate_id` -> `bad_on_unmeasured` -> `domain_error` -> `bit_budget_exceeded`. Shape walk: top level first (object and `schema` value -> `bad_schema`, then `unknown_key`, `missing_field`, `bad_type` in schema key order), then cards in index order (non-object -> `bad_type`, then `unknown_key`, `missing_field`, `bad_type` in card key order). Ids and rationals follow the same walk (top-level `eta`, `shortcut_budget`, then each card's id, falsify, weight).

## Closed DENY set (22)

1. `bad_argv`: argument count is not 2 or the subcommand is unknown
2. `io_error`: missing, unreadable, or not a regular file (`os.stat` + `S_ISREG` before opening; FIFOs and directories never hang)
3. `input_too_large`: more than 65536 bytes (at most 65537 bytes are read)
4. `bom_rejected`: leading EF BB BF; never stripped
5. `bad_utf8`: strict UTF-8 decode failed
6. `too_deep`: JSON nesting depth above 6, from the linear pre-scanner
7. `non_finite`: `NaN`, `Infinity` or `-Infinity` token (`parse_constant`)
8. `duplicate_key`: repeated key in any object (`object_pairs_hook`)
9. `bad_json`: any other `ValueError` from `json.loads` (syntax, trailing data, a 5,000-digit int)
10. `bad_schema`: top level is not an object, or `schema` is a string with the wrong value
11. `unknown_key`: a key outside the schema
12. `missing_field`: a schema key is absent (including `schema` itself)
13. `bad_type`: wrong JSON type: non-string `schema`, JSON float anywhere, `true` as an int, `1` as a bool, a non-object card
14. `bad_id`: id does not fully match `[a-z][a-z0-9_-]{0,31}`
15. `bad_rational`: rational string does not fully match the ASCII grammar
16. `empty_input`: K = 0
17. `insufficient_candidates`: K = 1
18. `count_cap`: K > 16, or steps, group, gamma, beta or checks out of range
19. `duplicate_id`: two cards share an id
20. `bad_on_unmeasured`: `on_unmeasured` is not `HOLD`
21. `domain_error`: falsify > 1, eta not in (0,1), weight <= 0, budget not in [0,1], `kind`/`rule` not in its enum (including `rule: "both"` in `gate`), refuted < 0 or refuted > checks
22. `bit_budget_exceeded`: an intermediate Fraction has a numerator or denominator above 8192 bits; no partial output

## Exact scenario table (F3)

pi0 = [1/10 genuine, 1/10 pure shortcut, 3/10 partial shortcut (falsify 1/2), 1/2 broken (falsify 1)], eta = 1/2, G = 8, gamma = beta = 1, T = 32, grid-placed start. Units of 2^-64: genuine / pure / partial / broken.

| Verifier | Rule | genuine | pure shortcut | partial shortcut | broken |
|---|---|---|---|---|---|
| one-sided | (a) promote | 9221127034430292901 | 9221127034430292888 | 4489962447689599 | 42401276228 |
| one-sided | (b) nopo | 6692593548673451857 | 6692593548673451842 | 2957743856302036234 | 2103813120060611683 |
| genuine refuted w.p. 1/10 | (a) promote | 3257486421448208059 | 15180617373812602954 | 8640168324160561 | 110124580042 |
| genuine refuted w.p. 1/10 | (b) nopo | 4675054451350149505 | 7643174164158294344 | 3593906914879024816 | 2534608543322082951 |

Every row sums to exactly 2^64; pure minus genuine is -13 units (a) and -15 units (b), rounding drift only. Reading (toy only): with a truly one-sided verifier (a) ends with more genuine share; with false negatives (a) drives the shortcut share to about 0.82 vs about 0.61 under (b).

## Files

- `nopo_gate.py`: CLI and engine.
- `oracle.py`: independent integer-only oracle (no Fraction, no shared code).
- `test_nopo_gate.py`: fixtures, O1-O5, hardening, latency, subprocess exit codes and determinism.
- `mutants.py`: 24 mutants, unmutated control, absent-anchor probe.
- `demo.py` / `transcript.md`: byte-equal demo.
- `fixtures/`: `simulate/`, `gate/`, `deny/` (one `<code>.json` per DENY code plus `<code>-<variant>.json`; `deny/io_error` is a directory) and `expected.json` (exact exit, stdout, stderr; `bad_argv` runs with subcommand `replay`, `bit_budget_exceeded` runs the full-cap input with the budget lowered to 4096).
- `run_tests.sh` / `test_output.txt`, `SHA256SUMS`.

## Checks

- O1 App. H identities; O2 support weight vs brute force over all 2^(G-1) label vectors (G <= 10, gamma 0..4); O3 the oracle reproduces every share on all simulate fixtures and 300 seeded configs (`random.Random(5454)`, K 2..6, steps 1..12) plus verdicts; O4 invariants (sum exactly 1, falsify-0 card never loses units under (b), equal-falsify cards hold an equal ratio unquantized for 4 steps, permuting kinds changes nothing); O5 the 48-row gate truth table as two-card batches with a neutral confirmed companion, plus all 576 two-card batches (covers c = 0).
- Mutants: the 16 PACK mutants plus budget `>=`, Fig. 3 gamma = 0, Bin(G, s) at the caller, a 4096-bit budget, unmeasured not counted as support, NaN checked after duplicates, `except JSONDecodeError` only, and an unclosed-string rescan. Every mutant must be killed by an assertion.

Run: `bash run_tests.sh` (its output equals `test_output.txt`), then `sha256sum -c SHA256SUMS`.

## Does NOT claim (on_unmeasured: HOLD)

- No LLM benchmark claims: no reproduction of any paper number (verifier statistics, main results, appendix gaps, transfer or scaling).
- No claim that NOPO beats RLVR in general; in this toy (a) wins on genuine share when the verifier is truly one-sided.
- Pure shortcuts are not separated by dynamics alone: under both rules a falsify-0 shortcut and a genuine card move in lock-step. NOPO's real leverage here is the promotion gate: holding unconfirmed cards instead of promoting them.
- No model, no sampling; the expected-value dynamics are a simplification. The gate is a promotion-discipline device, not a correctness oracle.
