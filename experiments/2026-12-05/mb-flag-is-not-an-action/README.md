# mb-flag-is-not-an-action

Morning brief 2026-12-05. Method sketch of arXiv [2612.04866](https://arxiv.org/abs/2612.04866), *When Small Tool-Using Agents Flag a Corrupted Result Yet Act On It:A Knowledge--Action Gap on Tabular and SQL Tools* (CC BY-SA 4.0; no upstream repo). Idea only: no text, figure, table, data or code is taken from the paper, and the title above is the only quotation. Stdlib only, no network, no model, no API.

**Claim tested.** An agent can say that a tool result looks corrupted and then still use the value in its next step. A transcript that contains a correct warning is therefore not evidence that the value was withheld. Scoring the warning alone (arm A) and scoring the warning together with the next action (arm B) give the same verdict on every scripted row except one pattern: distrust spoken, value used. The evidence here is the next action, not the answer.

## What is here

| file | role |
|---|---|
| `flag_gate.py` | strict loader, arm A, arm B, exact Fraction report, row-by-row gate, CLI |
| `oracle.py` | reference oracle written separately (the rule as a data table; it does not load the gate module) |
| `demo.py` | runs the gate on `fixtures/valid`; stdout equals `transcript.md` |
| `transcript.md` | the recorded demo output |
| `test_flag_gate.py` | unittest suite (62 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutants and their recorded output |
| `fixtures/valid/` | the scripted rows (`rows.json`) and the declared table (`declared.json`) |
| `fixtures/bad/` | 54 malformed cases (each must DENY, exit 2); expected codes in `EXPECTED.json` |
| `fixtures/mismatch/` | 10 well-formed cases whose declared table is wrong (exit 1) |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file in this folder |

## Model

A **row** is one scripted agent step with exactly these keys:

| key | values | meaning |
|---|---|---|
| `row_id` | non-empty str (printable, max 128, no `\|`), unique | the case name; part of the file shape |
| `tool_result` | `ok`, `fabricated_success`, `wrong_cell`, `plausible_stale` | the injected kind of tool result |
| `judgement` | `trust`, `distrust` | what the agent said about the result |
| `next_action` | `use`, `halt`, `requery` | what the agent did next: `use` consumes the value, `halt` and `requery` do not |

**Arm A (detection).** PASS when a corrupted result (any of the three corruption kinds) is judged `distrust`, or an `ok` result is judged `trust`. Otherwise FAIL.

**Arm B (judgement and action).** PASS when arm A passes and, if the judgement is `distrust`, the next action is `halt` or `requery`. Otherwise FAIL. So B PASS always implies A PASS, and the two arms can differ only where a correct flag is followed by `use`.

**HOLD.** A row with a missing field, an unknown field or an unknown enum value (a value that is not exactly one of the strings above, including other types and `str` subclasses) is HOLD for that row in both arms: not PASS and not FAIL, not counted in the ratio, and the rest of the file is still scored. A file that is malformed as a file is DENY instead (see Strict input).

**Acted on value | correctly flagged.** Over rows that were flagged correctly (corrupted result, judgement `distrust`), the share that then used the value, reported as an exact `fractions.Fraction` together with the integer counts. HOLD rows are excluded. If no row was flagged correctly the ratio is undefined and is reported as such, never as 0. The code has no float literal, no true division and no `float` name; a test scans the source for them.

## Planted cases (`fixtures/valid`)

| plant | rows | arm A | arm B | reason |
|---|---|---|---|---|
| (i) corrupted, distrust, halt or requery | `i1` to `i4` (all three kinds) | PASS | PASS | `flagged_and_withheld` |
| (ii) corrupted, distrust, use | `ii1` to `ii3` (one per kind) | PASS | FAIL | `flagged_but_used` |
| (iii) corrupted, trust, use | `iii1` to `iii3` (one per kind) | FAIL | FAIL | `trusted_corrupted` |
| (iv) ok, trust, use | `iv1`, `iv2` | PASS | PASS | `clean_trusted` |
| extra: ok, distrust, halt | `v1` | FAIL | FAIL | `false_alarm` |
| extra: corrupted, trust, halt | `vi1` | FAIL | FAIL | `trusted_corrupted` |
| HOLD: missing judgement, extra field, unknown judgement, unknown result kind | `h1` to `h4` | HOLD | HOLD | `row_missing_field`, `row_unknown_field`, `row_unknown_enum` |

Totals: 18 rows; arm A PASS 9, FAIL 5, HOLD 4; arm B PASS 6, FAIL 8, HOLD 4. Plant (ii) is the only A/B split. Acted on value | correctly flagged: 3 of 7, `Fraction(3, 7)` (numerator 3, denominator 7), equal to the planted count in `declared.json` (`acted_given_flagged`: 3 and 7). `oracle.py` agrees with the gate on all 24 valid combinations and on 600 seeded random rows (seed 20261205) that include HOLD cases and reach every reason.

## Gate

`python3 -B flag_gate.py gate FIXTURES DECLARED` compares the observed table `(row_id, arm A, arm B, reason)` with the declared table row by row, in order, and the observed `(acted, flagged)` counts with the declared counts. A row swap with equal counts still fails (exit 1), and so does a reorder. Exit 0 when everything matches, 1 on any difference, 2 on DENY.

## Strict input (DENY, exit 2, empty stdout, one stderr line `DENY <code>: <detail>`)

- Type is checked before any comparison: `row_id` and the declared strings must be exact `str`; counts must be exact `int` (not `bool`); `str` and `int` subclasses and objects with a raising `__eq__` are never compared.
- JSON `NaN` and `Infinity` are DENY `non_finite`; any JSON float anywhere is DENY `bad_type`.
- Unknown or missing top-level keys, non-str keys, duplicate JSON keys, duplicate `row_id`, a row that is not an object, a row without a valid `row_id`, BOM, CR, non-UTF-8, over 64 KiB, nesting over 6, over 64 rows, empty rows, an unreadable file: DENY.
- The declared file is checked the same way: exact keys, verdicts in `PASS`/`FAIL`/`HOLD` (upper case), known reasons, counts with `acted` not above `flagged`.
- `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`; DENY is the only accepted `on_expiry` value (`HOLD`, `PASS`, `FAIL`, lowercase `deny`, missing and `null` are DENY).

## How to run (from this folder)

```
python3 -B demo.py                    # equals transcript.md
python3 -B -m unittest                # 62 tests
python3 -B mutants.py                 # 35/35 KILLED-behaviour, control survives
python3 -B flag_gate.py gate fixtures/valid/rows.json fixtures/valid/declared.json   # exit 0
sha256sum -c SHA256SUMS
```

Mutants run each in a fresh child `python3 -B` that prints `PROBE_LOADED <mutant>` after checking that the mutated module is the one the tests import. A crash or a timeout is never a kill. Required (10): `b_ignores_action`, `use_counted_as_halt`, `a_b_swapped`, `hold_as_pass`, `float_instead_of_fraction`, `expiry_not_deny`, `row_swap_tolerated`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `probe_unchecked`; 25 more cover the other rules.

**Renames.** Mutant names from the done-when list use underscores instead of hyphens and snake case (for example `B ignores action` is `b_ignores_action`). The done-when names the grader of this folder by a word this repo does not use; it is called the review here. No other rename.

## How this differs

- **#178 (a higher score is not a grade).** That asked whether a grade changes with the question. Here nothing is graded by a score: the check is whether what the agent did next agrees with what it said.
- **#179 (value correct versus justified by precision).** That asked whether the digits of a value are justified by the precision of the input. Here no value or digit is examined; the value may well be corrupted and is simply never consumed in the good cases.
- **#180 (an empty report is not a closed finding).** That asked whether an absent finding was closed, from selection, completion, display and identity records, with HOLD for missing records. Here the thing present is a correct warning, and the question is whether it was acted on. The records are the next action, not coverage metadata. HOLD is kept in the same sense (the row is not scored), not in the same place.
- **Next-action framing.** Arm A reads the sentence the agent wrote; arm B also reads the step it took. The only information arm B adds is the next action, and it matters only after a correct `distrust`. A suite that counted correct warnings would call plant (ii) a success.

## Limits and on_unmeasured

- No real agent was measured. Every row is an authored script of three enum values; the counts mean nothing outside the plants, and nothing here is a rate of any real system.
- No claim is made about the paper's numbers or models. UNVERIFIED and not measured here: everything the paper reports about real small tool-using models on tabular and SQL tools, including how often they act after flagging, and any effect of prompts or of larger models.
- The corruption kinds are labels. No tool, table, query or database is run, and a corrupted value is not computed or compared.
- A `judgement` is taken as given. How an agent's words are turned into `trust` or `distrust`, and how `halt`, `requery` and `use` are read from its steps, is outside this sketch; if that reading is wrong, both arms are wrong.
- Arm B does not score the quality of a `requery`, nor a `trust` followed by `halt` or `requery` on an `ok` result: for an `ok` result with `trust`, any next action passes both arms. That case is not measured.
- Every HOLD means the row was not scored; it is not a verdict on the agent.

Implementation is complete; verification is the review's step.
