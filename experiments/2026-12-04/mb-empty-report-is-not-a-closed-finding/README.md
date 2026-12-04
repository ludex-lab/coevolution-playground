# mb-empty-report-is-not-a-closed-finding

Morning brief 2026-12-04. Method sketch of arXiv [2612.02546](https://arxiv.org/abs/2612.02546), *Did the Finding Go Away? Evidence for Closing Automated Code Review Findings* (Luo, Wang; CC BY 4.0; no upstream repo). Idea only: no code, data or tool output is taken from the paper. Stdlib only, no network, no model, no API.

**Claim tested.** A code review finding can vanish from a report because the code was repaired, because the review never selected the file or did not finish, or because a display filter hid it. The same empty report can follow a repair and an unchanged finding. Closing a finding therefore needs the selection, completion, display and identity records together; when any of them is missing or negative, the honest verdict is HOLD (needs an independent source check), never CLOSED.

## What is here

| file | role |
|---|---|
| `closure_gate.py` | strict loader, arm A, arm B, row-by-row gate, CLI |
| `oracle.py` | reference oracle for arm B, written separately (the rule as a data table; does not load the gate module) |
| `demo.py` | runs the gate on `fixtures/valid`; stdout equals `verdicts.md` |
| `test_closure_gate.py` | unittest suite (39 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutants and their recorded output |
| `fixtures/valid/` | the planted rows (`world.json`), the declared table (`declared.json`), `pins.txt` |
| `fixtures/bad/` | 50 malformed or unpinned cases (each must DENY, exit 2); expected codes in `EXPECTED.json` |
| `fixtures/mismatch/` | 7 well-formed cases whose declared table is wrong (exit 1) |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file in this folder |

## Model

A **row** tracks one finding that was found before a change. Exactly these keys, exact types (no subclasses; `bool` is never a number):

| key | type | meaning |
|---|---|---|
| `finding_id`, `file` | non-empty str (printable, max 128, no `\|`) | identity of the finding and its file |
| `before_found` | bool, must be `true` | the finding existed before the change (else DENY `not_found_before`) |
| `after_report_lists` | bool | the after-report still lists the finding |
| `file_selected` | bool or `null` | the after-scan selected the file; `null` means the tool left no record |
| `scan_completed` | bool or `null` | the after-scan finished; `null` means no record |
| `display_filter_hides` | bool or `null` | a display filter would hide the finding; `null` means no record |
| `identity_tracked` | `"gone"`, `"present"` or `null` | what identity tracking across the change says about this finding |
| `source_says_fixed` | bool | authored ground truth for the oracle checks and the plants; **neither arm reads it** |

**Arm A (absent means closed):** OPEN when the after-report lists the finding, else CLOSED.

**Arm B (records must agree):** OPEN `still_listed` when listed. Otherwise, in this order:
1. `file_selected` is not `true` → HOLD `selection_unproven`
2. `scan_completed` is not `true` → HOLD `completion_unproven`
3. `display_filter_hides` is not `false` → HOLD `display_unproven`
4. `identity_tracked` is `"present"` → REOPEN `identity_still_present`
5. `identity_tracked` is `null` → HOLD `identity_unproven`
6. else (`"gone"`) → CLOSED `evidence_complete`

A missing record (`null`) is treated like a negative one: it can only hold. Every HOLD means "needs independent source check". Arm B never reads `source_says_fixed`; a test flips it on every plant and on 200 seeded random rows and checks that arm B does not change.

**How arm B detects plant (iv).** Coverage metadata alone cannot separate (i) from (iv): both have the same empty report and the same selection, completion and display records (a test checks this pairing field by field). Only identity tracking differs, so arm B gives REOPEN when it says the finding is still present and HOLD when there is no identity record.

## Planted cases (`fixtures/valid`)

| finding_id | arm A | arm B | case |
|---|---|---|---|
| `f1_real_repair` | CLOSED | CLOSED evidence_complete | (i) real repair with full records |
| `f2_not_selected` | CLOSED | HOLD selection_unproven | (ii) file not selected, empty report |
| `f3_display_filtered` | CLOSED | HOLD display_unproven | (iii) scanned but display-filtered |
| `f4_unchanged_control` | CLOSED | REOPEN identity_still_present | (iv) paired control of (i): same empty report and coverage, source unchanged |
| `f5_scan_incomplete` | CLOSED | HOLD completion_unproven | (v) scan did not complete (source was in fact fixed: arm B still holds) |
| `f6_still_listed` | OPEN | OPEN still_listed | still listed |
| `f7_no_identity_record` | CLOSED | HOLD identity_unproven | full coverage, no identity record |
| `f8_selection_unrecorded` | CLOSED | HOLD selection_unproven | selection record missing (`null`) |
| `f9_filter_unrecorded` | CLOSED | HOLD display_unproven | display record missing (`null`) |
| `f10_listed_unscanned` | OPEN | OPEN still_listed | listed even though coverage records are poor |

Totals: 10 rows; arm A CLOSED 8, arm B CLOSED 1, arm B HOLD 6. CLOSED while the authored source is unchanged: arm A 3 (f2, f3, f4), arm B 0.

## Gate

The observed table `(finding_id, arm A, arm B, arm B reason)` is compared with `declared.json` row by row, in order. A row swap with equal counts still fails (exit 1), and so does a reorder. `oracle.py` agrees with arm B on all 10 plants and on 600 seeded random rows (seed 20261204), which reach every arm B reason.

## Strict input (DENY, exit 2, empty stdout, one stderr line `DENY <code>: <detail>`)

- Type is checked before any lookup or comparison: `bool` fields must be real `bool`; `int` 0/1, floats, NaN, +/-inf, strings, `str`/`int` subclasses and objects with a raising `__eq__` are DENY `bad_type` and are never compared. JSON `NaN`/`Infinity` literals are DENY `non_finite`; any JSON float is DENY `bad_type` (no field takes one).
- Unknown or missing keys (`bad_keys`), non-str keys, duplicate JSON keys, duplicate `finding_id`, BOM, CR, non-UTF-8, over 64 KiB, nesting over 6, over 64 rows, empty rows: DENY.
- `world.json` and `declared.json` must match `pins.txt` (sha256 and size); unpinned or mismatched input is DENY.
- `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`; DENY is the only accepted `on_expiry` value (`HOLD`, `CLOSED`, lowercase `deny`, missing and `null` are DENY).

## How to run (from this folder)

```
python3 -B demo.py                    # equals verdicts.md
python3 -B -m unittest                # 39 tests
python3 -B mutants.py                 # 32/32 KILLED-behaviour, control survives
python3 -B closure_gate.py --case fixtures/bad/nan_literal   # exit 2
sha256sum -c SHA256SUMS
```

Mutants run each in a fresh child `python3 -B` that prints `PROBE_LOADED <mutant>` after checking that the mutated module is the one the tests import. A crash or a timeout is never a kill. Required (12): `absent_means_closed_in_b`, `selection_check_dropped`, `completion_check_dropped`, `display_filter_ignored`, `identity_check_dropped`, `b_reads_source_says_fixed`, `type_check_dropped`, `expiry_not_deny`, `row_swap_tolerated`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `probe_unchecked`.

**Renames.** Mutant names from the done-when list use underscores instead of hyphens (for example `B-reads-source_says_fixed` is `b_reads_source_says_fixed`). The done-when names the grader of this folder by a word this repo does not use; it is called the review here. No other rename.

## How this differs

- Not #174 (is code that nothing else references unused?): that asked whether something is unused from a reverse lookup; here a finding is absent from a report and the question is whether it was fixed, from coverage, completion, display and identity records.
- Not #171 (a stale certificate versus a new risk): nothing here expires; the records are from the same after-scan.
- Not #178 (the grade must change with the question) or #179 (digits justified by input precision): no grade or number is checked; the verdict is about what an empty report can prove.

## Limits

- 10 authored rows; counts mean nothing outside the plants.
- The records are authored booleans; no scanner, history updater or report is run, and nothing is said about how often real tools produce each record.
- Identity tracking is taken as given. If it is wrong, arm B is wrong too; the paper's warning that coverage metadata alone cannot establish repair is why arm B never closes without it.
- The check order (selection, completion, display, identity) fixes which reason a row with several gaps reports; all of them hold.

## on_unmeasured (UNVERIFIED; author-reported, from the abstract, not measured here)

- UNVERIFIED: the study uses three single-file public repairs in CPython, NumPy and Apache HBase, with authored controls.
- UNVERIFIED: in the paired controls the same empty report followed both a repair and an unchanged finding.
- UNVERIFIED: broader reporting recovered findings that were scanned but not displayed; file selection and completion records distinguished a completed check from one that did not select the target.
- UNVERIFIED: the history updater preserved warning identity across recurrence, and a native class inventory distinguished field removal from partial analysis; warning records with the same coverage metadata could not establish repair.

Implementation is complete; verification is the review's step.
