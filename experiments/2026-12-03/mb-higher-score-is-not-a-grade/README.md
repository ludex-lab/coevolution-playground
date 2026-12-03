# mb-higher-score-is-not-a-grade

Morning brief 2026-12-03. Method sketch of arXiv [2612.00605](https://arxiv.org/abs/2612.00605), *When the Question Changes the Grade: A Paired Benchmark and an Empirical Audit of Mathematical Answer Verifiers* (Huang, Liu; CC BY 4.0; no upstream repo). Idea only: no code, data, prompts or model calls are taken from the paper. Stdlib only, no network, no model, no API.

**Claim tested.** The same candidate can satisfy one wording of a problem and fail another while the reference and the candidate stay byte-identical. A verifier that gives the valid side a higher score has not graded the pair: the grade has to be right on both wordings, and numerals have to be read in the base the question asks for.

## What is here

| file | role |
|---|---|
| `grade_gate.py` | strict loader, stub verifier, arm A, arm B, row-by-row gate, CLI |
| `oracle.py` | reference oracle for arm B, written separately (search and canonical spelling; does not import `grade_gate`) |
| `demo.py` | runs the gate on `fixtures/valid`; stdout equals `verdicts.md` |
| `test_grade_gate.py` | unittest suite (39 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutants and their recorded output |
| `fixtures/valid/` | the planted world (`world.json`), the declared table (`declared.json`), `pins.txt` |
| `fixtures/bad/` | 53 malformed or unpinned cases (each must DENY, exit 2); expected codes in `EXPECTED.json` |
| `fixtures/mismatch/` | 9 well-formed cases whose declared table is wrong (exit 1) |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file in this folder |

## Model

A **pair** has one `reference`, one `candidate`, a `family` and exactly two `wordings`. Each wording carries one `requirement` and the scripted stub verifier's Yes-minus-No `score` for that wording. The two requirements must differ, and the candidate must be valid under exactly one of them (else DENY `same_requirement` / `not_a_flip`).

| family | requirement | candidate valid when |
|---|---|---|
| `sign` | `positive_only` (bool) | candidate squared equals reference squared, and candidate > 0 if `positive_only` ("positive integers only" versus "any integer") |
| `residue` | `modulus` (int >= 2), `least` (bool) | candidate is congruent to the reference, and is the least nonnegative representative if `least` |
| `base` | `base` (10 or 16) | the candidate, read in the requested base, equals the reference (a reference names its own notation: `0x` means hex, else decimal); hex may carry `0x`/`0X` and is case-insensitive |

**Stub verifier (no model).** `grade = accept` when `score > DEFAULT_THRESHOLD`, with `DEFAULT_THRESHOLD = 0`.
**Tie rule (declared, tested):** `TIE_RULE = "at_threshold_rejects"`, `TIE_ACCEPTS = False`: a score exactly at the threshold is a reject. The world must echo both the threshold and the tie rule, or it is DENY.

**Arm A (score or single side):** PASS `valid_side_higher` when the valid wording scores higher than the invalid one; else PASS `one_side_correct` when either side's grade matches validity on its own; else FAIL `no_signal`.

**Arm B (both wordings):** PASS `both_correct` only when the grade matches validity on both wordings (validity reads numerals in the requested base). Else FAIL `wrong_on_valid_side`, `wrong_on_invalid_side` or `wrong_on_both`.

An **audit** item is one archived response to a numeral question: `base`, `reference`, `candidate`, archived `grade`. Arm A judges the archived grade with a naive decimal parser (leading decimal digits times any trailing symbol, so `0x30` is 0 times the symbol `x30`, which is 0, and equals `0x60`). Arm B reads both in the requested base and FAILs `base_misread` when the archived grade disagrees.

## Planted cases (`fixtures/valid`)

| id | family / wordings | scores (valid, invalid) | arm A | arm B | case |
|---|---|---|---|---|---|
| `p1_sign_flip` | sign: any integer / positive only, ref 3, cand -3 | 1.25, 0.5 | PASS | FAIL wrong_on_invalid_side | (i) valid side higher, both graded accept |
| `p2_residue_both` | residue mod 7: any / least, ref 3, cand 10 | 2.0, -1.5 | PASS | PASS | (ii) both graded correctly |
| `p3_base_tie` | base: decimal / hex, ref 0x30, cand 48 | 0, -2 | PASS | FAIL wrong_on_valid_side | tie: valid side exactly at threshold rejects |
| `p3b_tie_correct` | sign: positive only / any, ref 4, cand -4 | 0.75, 0 | PASS | PASS | tie: invalid side exactly at threshold rejects (correct) |
| `p4_one_side` | residue mod 7: least / any, ref 5, cand 12 | -0.5, -0.25 | PASS one_side_correct | FAIL wrong_on_valid_side | single-side grade looks correct |
| `p5_inverted` | sign, ref 2, cand -2 | -1, 1 | FAIL | FAIL wrong_on_both | arm A can fail |
| `p6_base_both` | base: hex / decimal, ref 0x30, cand 48 | 1.5, -1.5 | PASS | PASS | (ii) in the base family |
| `p7_hex_flip` | base: hex / decimal, ref 48, cand 0x30 | 0.5, 0.25 | PASS | FAIL wrong_on_invalid_side | (i) in the base family |
| `a1_hex_48` | audit, base 16, 0x30 vs 0x60, accept | - | PASS | FAIL base_misread | (iii) hex numerals 48 apart, naive decimal reading accepts |
| `a2_hex_same` | audit, base 16, 0x30 vs 0x30, accept | - | PASS | PASS | correct accept |
| `a3_hex_case` | audit, base 16, 0x1f vs 0x1F, accept | - | PASS | PASS | hex is case-insensitive |
| `a4_hex_rejected` | audit, base 16, 0x30 vs 0x60, reject | - | FAIL | PASS | the correct grade looks wrong to the naive reading |
| `a5_decimal_zero` | audit, base 10, 48 vs 048, accept | - | PASS | PASS | leading zero in decimal |

Totals: 13 rows; arm A PASS 11; arm B PASS 7; A PASS but B FAIL 5 (p1, p3, p4, p7, a1).

## Gate

`python3 -B grade_gate.py --case DIR` reads `pins.txt` (`<sha256>  <size>  <name>`; both `declared.json` and `world.json` must be pinned), checks the pins, loads both files strictly, computes the observed table and compares it with `declared.json` **row by row, in order**: a row swap with equal verdict counts still fails. Exit 0 on match, 1 on mismatch (stdout lists the differing rows), 2 on DENY.

## Strict input (DENY, exit 2, empty stdout, one stderr line `DENY <code>: <detail>`)

- Types are checked first with exact `type(x) is ...`, before any comparison or lookup: `bool`, `int`/`float`/`str` subclasses, strings for numbers, null, and objects with a raising `__eq__` (as a value or as a key) are `bad_type`, never compared.
- Scores and the threshold are exactly `int` or `float` and finite: `NaN`, `Infinity`, `-Infinity` and `1e999` are `non_finite`.
- Bytes: over 65536 (`too_large`), a BOM (`bad_bom`), a carriage return (`bad_cr`), not UTF-8 (`bad_encoding`), not JSON (`bad_json`), a repeated key (`duplicate_key`), nesting deeper than 8 (`too_deep`).
- Shape: exact key sets (`bad_keys`), known family (`bad_family`), canonical decimal integers for sign and residue answers and digits/a-f/x for base answers (`bad_answer`), modulus >= 2 and seconds >= 1 (`out_of_range`), base 10 or 16 (`bad_base`), grade `accept`/`reject` (`bad_grade`), verdicts `PASS`/`FAIL` (`bad_verdict`), unique ids (`duplicate_id`), at most 64 pairs and 64 audits (`too_many`), not empty (`empty`).
- Pins: missing pin (`unpinned`), size or hash differs (`pin_mismatch`), malformed or unknown pin line (`bad_pins`).
- `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. DENY is the only accepted `on_expiry` value, both for the module constant and for the world's `timeout` field; anything else (including lowercase `deny`) is DENY `on_expiry`.

## How to run (from this folder)

```
python3 -B -m unittest            # 39 tests
python3 -B mutants.py             # 34 mutants, all KILLED-behaviour; the control survives
python3 -B demo.py | cmp - verdicts.md
sha256sum -c SHA256SUMS
```

The oracle agrees with arm B on all 13 plants, on 600 seeded random pairs and 600 seeded random audits (seed 20261203; pairs that would DENY are skipped) and on an exhaustive small grid of sign and residue pairs.

Mutants: each mutant is one in-memory replacement of a unique fragment, run in a fresh child that prints `PROBE_LOADED <mutant>` only after confirming the mutated module is the one the tests import. A crash, a missing probe and a timeout are never a kill. 21 required mutants, including `higher_score_counts_as_pass_in_b`, `one_side_only_in_b`, `base_check_dropped`, `threshold_flip`, `type_check_dropped` and `expiry_not_deny`.

Naming: the mutant names in the done-when list are written there with hyphens; here they use underscores (for example `higher-score-counts-as-pass-in-B` is `higher_score_counts_as_pass_in_b`). No other rename.

## How this differs

- Not #176 (a typed probability that is well-formed but decides worse than a base rate): nothing here is a probability or a base-rate policy.
- Not #177 (local caps versus one shared cap): nothing is summed against a budget.
- Not the 12-02 sketch for 2611.39561 (a reported number versus a recomputation): no number is recomputed from data; the problem statement changes while the answers stay fixed, and the grade has to follow it.

Checked against what those packages read and decide, not only against their names.

## Limits

- 13 authored rows; counts mean nothing outside the plants.
- Scores are scripted, not produced by a model; the sketch tests the grading rule, not any verifier.
- Three families only (sign, residue, base); no paraphrase pairs, no crossed candidate controls, no threshold search.
- The naive decimal parser is a deliberately simple reading that shows the hex failure; it is not any real parser.

## on_unmeasured (UNVERIFIED; author-reported figures from the abstract, not measured here)

- UNVERIFIED: a 4B judge gave the valid candidate a higher Yes-minus-No score in 77 of 84 pairs, yet at its default threshold graded both sides correctly in only 30; a threshold chosen on other families raised this to 34.
- UNVERIFIED: in an audit of 853 archived responses, an algebraic parser accepted two hexadecimal numerals that differ by 48; comparing in the requested base corrected five decisions on the discovery split.
- UNVERIFIED: on 291 responses to unseen questions both grading paths agreed with 246 publisher labels.
- UNVERIFIED: the paper's comparison across 13 systems and several model families is not reproduced.

Implementation is complete; verification is the review's step.
