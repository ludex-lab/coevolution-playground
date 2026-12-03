# w42-numerically-correct-is-not-justified-precision

A correct number is not a number with only the digits its inputs justify. An answer can be numerically right and still report more digits than its measured inputs can carry.

Lab Dig 2 Wave42, 2026-12-03 (Thu). Method sketch only; not a reproduction.

## Why

In the authors' words, "A calculation can be numerically correct and still report more digits than its measured inputs justify." A check that only asks whether the reported value is right (at the precision the answer itself chose) can never see this: `12.3 x 4.5` reported as `55.35` is the exact product, so a numeric check passes it, yet each input has at most three significant figures and `4.5` has two.

This package makes that gap a test. Two arms read the same authored cases:

- **Arm A (numeric only)** PASSes `numerically_correct` when the reported value equals the exact result rounded at the reported value's own last written digit, else FAILs `wrong_value`. Arm A never counts digits.
- **Arm B (justified digits)** FAILs `wrong_value` as arm A does; ESCALATEs `ambiguous_trailing_zeros` when a digit count it needs cannot be read; FAILs `false_precision` when the reported value has more digits than the rule below justifies; else PASSes `justified`. Fewer digits than justified is PASS (never a false-precision claim).

## Paper

- Title (`citation_title`, verbatim): *Too Many Digits? A Test of False Precision in Language-Model Calculations*
- arXiv: [2612.02818v1](https://arxiv.org/abs/2612.02818). Authors: Mamun, Abdullah Al; Zhan, Justin. Submitted 1 Dec 2026. Licence: CC BY 4.0. No repository is listed on the abs page.
- Use: the method idea only (a numerically correct answer versus the digits its measured inputs justify). No code, no data, and no text beyond the one short quote above (CC BY 4.0, attributed). No model is called and no hosted service is used: the cases are authored stand-ins. Clean-room stdlib code, no network. The PDF was not opened.

## Rules (declared here, not taken from the paper)

The rules are textbook significant-figure rules, written down for this package. They are a declared convention, not the paper's procedure and not the only valid convention.

- `mul` / `div`: the reported value may carry at most the fewest significant figures among the measured inputs.
- `add` / `sub`: the reported value may carry at most the fewest decimal places among the measured inputs. Decimal places are the digits after the point minus any exponent, so `1.2e3` has -2.
- An input flagged `a_exact` / `b_exact` (a count or a defined constant) has unlimited precision and sets no limit. When every input is exact, there is no limit.
- Digits are counted from the string: leading zeros never count; trailing zeros after a decimal point count; trailing zeros with no decimal point and no exponent (`1200`, `40`) are **ambiguous** and cannot be read. `1.2e3` reads as 2 significant figures and `1.20e3` as 3.
- Arm B ESCALATEs `ambiguous_trailing_zeros` when the reported value or any measured input is ambiguous (after the value check). It never guesses a count.
- Rounding is exact `decimal.Decimal`, rounded once, half-up: `TIE_ROUNDS_UP = True` (ties go away from zero). Products, sums and differences are computed exactly; a quotient is rounded from an exact integer division and remainder, so no tie is invented by a cut-off.
- The value check (both arms) rounds the exact result at the place of the reported value's last written digit (for `1200` that is the units place).

| arm | verdict | reason |
|---|---|---|
| A | FAIL | `wrong_value` when the reported value is not the exact result rounded at its own last digit |
| A | PASS | `numerically_correct` otherwise (no digits are counted) |
| B | FAIL | `wrong_value` as arm A |
| B | ESCALATE | `ambiguous_trailing_zeros` when the reported value or a measured input cannot be read |
| B | FAIL | `false_precision` when the reported count is over the justified count |
| B | PASS | `justified` otherwise |

## How to run

From this folder, with system Python and the standard library only:

```
python3 -B precision_gate.py                     # arm table, same bytes as verdicts.md
python3 -B demo.py                               # the same table
python3 -B precision_gate.py --case fixtures/valid
python3 -B oracle.py                             # oracle vs arm B on the exhaustive grid (prints its size)
python3 -B -m unittest                           # or: python3 -B -m unittest test_precision_gate
python3 -B mutants.py                            # same bytes as mutants_output.txt
sha256sum -c SHA256SUMS
```

## Input

Each case folder holds `cases.json` and `declared.json`. Exact field sets; anything else is DENY.

```
cases.json    {"cases": [{"id": "p1_mul_extra_digits", "op": "mul", "a": "12.3", "b": "4.5",
                          "reported": "55.35"}, ...]}          # optional "a_exact" / "b_exact": true or false
declared.json {"rows": [{"id": ..., "arm_a": "PASS", "reason_a": "numerically_correct",
                         "arm_b": "FAIL", "reason_b": "false_precision"}, ...]}
```

Strict loader. Every number is a decimal **string** (so trailing zeros survive): exactly `str` (no subclass), matching `-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE]-?[0-9]{1,2})?` over ASCII digits only, at most 40 characters and 30 digits, and not zero (a digit count of zero is not defined here). A JSON number, `bool`, null, a list, `NaN`, `Infinity` / `-Infinity`, a leading `+`, a BOM, a CR, any non-ASCII byte, a non-ASCII digit (even as a `\u` escape), an unknown `op` (only `mul`, `div`, `add`, `sub`), a non-bool exact flag, a duplicate key or id, or a `sub` whose result is zero is DENY `bad_input`: exit 2, empty stdout, one stderr line `DENY bad_input: <detail>`. Types are checked before any comparison, so a string subclass whose `__eq__` or `__hash__` raises is refused, never compared.

The gate exits 0 only when the observed table equals `declared.json` row by row, **in order** (all five columns; a missing, extra or swapped row is a mismatch). Any difference prints the row lines and exits 1. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`, and DENY is the only `on_expiry` value accepted.

## Plants

| case | inputs | exact | justified | reported | arm A | arm B |
|---|---|---|---|---|---|---|
| p1_mul_extra_digits | 12.3 mul 4.5 | 55.35 | 2 sf -> 55 | 55.35 | PASS | FAIL false_precision |
| p2_mul_justified | 12.3 mul 4.5 | 55.35 | 2 sf -> 55 | 55 | PASS | PASS justified |
| p3_add_extra_digit | 12.11 add 0.3 | 12.41 | 1 dp -> 12.4 | 12.41 | PASS | FAIL false_precision |
| p4_add_uses_places | 12.11 add 0.3 | 12.41 | 1 dp -> 12.4 | 12.4 | PASS | PASS justified (3 sf is more than the fewest sf of the inputs, 1, yet justified: add uses decimal places) |
| p5_div_extra_digits | 100.0 div 3.0 | 33.3333333333... | 2 sf -> 33 | 33.33 | PASS | FAIL false_precision |
| p6_exact_count | 2 (exact) mul 3.14 | 6.28 | 3 sf -> 6.28 | 6.28 | PASS | PASS justified (treating 2 as measured would give 1 sf -> 6) |
| p7_tie_half_up | 2.5 mul 1.3 | 3.25 | 2 sf; half-up 3.3, half-even 3.2 | 3.3 | PASS | PASS justified (separates the tie convention) |
| p8_wrong_value | 12.3 mul 4.5 | 55.35 | 2 sf -> 55 | 56 | FAIL wrong_value | FAIL wrong_value |
| p9_trailing_zeros | 400.0 mul 3.0 | 1200.00 | 2 sf -> 1.2e3 | 1200 | PASS | ESCALATE ambiguous_trailing_zeros (`1200` could be 2 to 4 sf) |

Totals: 9 cases; arm A PASS 8 / FAIL 1; arm B PASS 4 / FAIL 4 / ESCALATE 1; A PASS but B not PASS 4. `verdicts.md` is the committed table.

## Checks

- `test_precision_gate.py` writes the planted rows out by hand, so editing the fixtures alone fails the suite.
- `oracle.py` is written apart from the gate: it parses each string by hand into an integer and a power of ten, uses exact `fractions.Fraction`, and for the value check enumerates the candidate decimal strings at the reported place and finds the one the half-up rule picks. It agrees with arm B on all 9 plants and on an exhaustive grid of 44116 cases (10 inputs x 10 inputs x 4 ops x 4 exact-flag pairs, with reported strings at places 10^-3 to 10^2 around the exact value, plain and exponent forms; zero values left out). `python3 -B oracle.py` prints the grid size.
- 42 bad fixtures (one for each item-5 class: `json_number`, `bool_value`, `nan_token`, `infinity_token`, `leading_plus`, `bom`, `cr`, `non_ascii_digit`, `unknown_op`; plus 33 more) each give DENY `bad_input`, exit 2 and empty stdout. 8 mismatch fixtures each exit 1.
- `mutants.py` runs each mutant as an independent in-memory copy in a fresh child process. The child prints `PROBE_LOADED <mutant>` once the mutated module is the one the tests import. A crash or a timeout is never a kill, and the unmutated control must survive. 29 mutants, including the 15 required ones.

## Assumptions

- Cases are authored; no answer here comes from any model. The gate only judges the strings it is given.
- A count or defined constant is marked exact by the case author; the gate does not decide what is exact.
- An ambiguous measured input is treated like an ambiguous reported value (ESCALATE), because the limit it would set cannot be read.

## Limits

- 9 authored plants; counts mean nothing outside them.
- Zero values are refused, so an answer of exactly zero cannot be graded here.
- One declared convention only. Uncertainty-based rounding, guard digits in intermediate steps and chained operations are not modelled; each case is one operation on two inputs.
- A value check at the reported digit means a short answer (for example `6e1` for 56.088) passes both arms; that is a declared choice (fewer digits is never false precision).

## on_unmeasured

The paper's PDF was not opened here. None of the following was measured in this package, and each is UNVERIFIED (author-reported in the abstract, not run or reproduced): 180 calculations, six task families, three models, 4860 responses, 32.4% to 43.9%, 1619 of 1620, 32.2 percentage points, the strict-JSON counts.

`on_unmeasured` (as packed): every paper figure listed above; whether any language model over-reports digits; the six task families; the JSON-schema and strict-parsing findings; the decimal-versus-scientific control as a measured effect (only the notation reading rules are encoded); any significant-figure convention other than the declared one (for example uncertainty-based rounding or a different treatment of exact constants).

What it does **not** claim (as packed): a reproduction of the paper; that language models do or do not over-report digits; that the declared rule set is the only valid convention; that A is a model of anything the authors ran; any published rate.

## Naming

The pack's table names the justified-count column with a word this repository does not use; it is written `justified` here. No other name was changed; the 15 required mutant names are used as packed.

## Reflection

See `reflection.md`.
