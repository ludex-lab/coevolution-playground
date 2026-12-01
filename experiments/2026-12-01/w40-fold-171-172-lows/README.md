# w40-fold-171-172-lows

A fold of `experiments/2026-11-29/w38-stale-cert-misses-new-risk` (#171) and `experiments/2026-11-30/mb-field-check-vs-composition` (#172), not a new experiment. It closes the five deferred review items still present on main: #171 L1, I1 and I2, and #172 L1 and L2.

Lab Dig 2 Wave40 (Tue 2026-12-01, track 검증). Method sketch only; not a reproduction.

The two subfolders are self-contained adapted copies of this lab's own #171 and #172 code. They import neither merged folder. **The merged #171 and #172 folders are unchanged.** See also: `experiments/2026-11-29/w38-stale-cert-misses-new-risk` and `experiments/2026-11-30/mb-field-check-vs-composition`.

## What the fold closes

| item | where | change | pinned by |
|---|---|---|---|
| #171 L1 | `stale-cert/` | a `world_after` trap: arm A gets a world table that raises on any read of `world_after` through `get`, `__getitem__`, `values` or `items`; arm A must return `("PASS", "ok")` without raising | `WorldAfterTrap`; `a_silent_peek` and `a_silent_peek_get` KILLED |
| #171 I1 | `stale-cert/` | `classify()` takes the stale / still-valid split from `new_risk_inside()`; it no longer repeats arm B's `safe & after["unsafe"]` | `SplitSweep` (255 obstacle sets, reference in the test); `b_intersection_only` and `classify_split_only` both KILLED |
| #171 I2 | `stale-cert/` | no `cert_already_unsafe` return in `arm_a` or `arm_b`; the loader DENY and its bad fixture are unchanged | `ArmReasons`; bad fixture `cert_already_unsafe` (exit 2, empty stdout, one line) |
| #172 L1 | `field-check/` | `Name`, `ZIP` and `zip ` each DENY `unknown_field`; the group counts use `p[n]` and `target[n]`, so an unknown name raises instead of counting everyone | `ExactFieldNames`; `m_casefold_field` and three `.get` mutants KILLED |
| #172 L2 | `field-check/` | a measured arm C: l-diversity with l = 2 over `diagnosis` in the released-field group, declared as its own `arm_c` column | `ArmC` (exhaustive sweep, 12 subjects x 16 subsets); `c_ignores_homogeneity` KILLED |

## Arm C on #172's plants (measured)

Arms A and B, and the class column, equal #172's 16-row declared table. Of arm B's 7 PASS rows:

| claim | group size | diagnoses in group | arm B | arm C (l=2 over diagnosis) |
|---|---|---|---|---|
| empty_release | 12 | 3 | PASS | PASS |
| at_k_zip_year_sex | 3 | 1 (asthma) | PASS | FAIL (homogeneous) |
| at_k_job | 3 | 2 | PASS | PASS |
| at_k_year_sex | 3 | 2 | PASS | PASS |
| above_k_zip_year | 4 | 1 (asthma) | PASS | FAIL (homogeneous) |
| above_k_sex | 6 | 3 | PASS | PASS |
| above_k_zip | 5 | 1 (asthma) | PASS | FAIL (homogeneous) |

The other 9 rows are arm B FAIL, and arm C FAILs them with arm B's reason. Arm A PASS 13, arm B PASS 7, arm C PASS 4.

## How to run

```
cd experiments/2026-12-01/w40-fold-171-172-lows
python3 -B demo.py                  # both verdict tables; same bytes as verdicts.md
sha256sum -c SHA256SUMS
cd stale-cert && python3 -B -m unittest && python3 -B mutants.py && cd ..
cd field-check && python3 -B -m unittest && python3 -B mutants.py && cd ..
```

Each suite runs from its own folder, as the merged packages did; the two modules are not imported across folders.

## Results

- `stale-cert`: 55 tests (49 from #171, 6 new). Mutants 23 of 23 KILLED-behaviour, 15 required.
- `field-check`: 65 tests (50 from #172, 15 new). Mutants 34 of 34 KILLED-behaviour, 19 required.
- Total: 120 tests, 57 of 57 mutants KILLED-behaviour, 34 required, 0 crash, 0 timeout, 0 survived.
- A kill is a test assertion failure after the child prints the mutant's load marker. A crash (load failure or errors only) and a timeout are never kills. Every runner uses `TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}`.
- `mutants_output.txt` in each suite is the runner's stdout, the same bytes on two runs.
- `python3 -B demo.py` gives the same bytes on two runs, equal to `verdicts.md`.

## Limits

- `cert_already_unsafe` is a parser DENY, not an arm verdict: a certificate unsafe in its own issue world never reaches the arms.
- The `world_after` trap covers `get`, `__getitem__`, `values` and `items`; a read through another path (for example calling `dict.__getitem__` on the table directly) is not trapped.
- Arm C is distinct l-diversity with l = 2 over one sensitive field. It is not entropy or recursive l-diversity and not t-closeness: a group with 2 diagnoses where one dominates still passes.
- The plants are the merged packages' own fixtures (a 3x3 grid with 3 worlds; 12 people with 16 claims). Rates mean nothing outside them.
- The `arm_c` column changes the `declared.json` schema in this copy, so every `declared.json` here carries `arm_c` and its pin was refreshed. The fixtures in the merged #172 folder are not valid input for this copy, and the reverse.
- Raw-byte bad fixtures (`bad_bom`, `bad_cr`, `bad_encoding`) depend on exact bytes; normalising line endings would break them.

## on_unmeasured

- Not a reproduction of either source paper. No paper figure is reproduced or verified here; the two subfolder READMEs list each paper's author-reported claims as UNVERIFIED.
- Arm C is not a reproduction of any published l-diversity rate, or of the #172 paper's legal "harm" claim.
- Diagnosis mixes for the rows the review did not name are whatever the pinned population shows; they were computed, not chosen.

## Files

- `README.md`, `demo.py`, `verdicts.md`, `SHA256SUMS` (covers every file in the fold, including both suite `SHA256SUMS`).
- `stale-cert/`: the #171 fold (`cert_gate.py`, `test_cert_gate.py`, `mutants.py`, `mutants_output.txt`, `demo.py`, `verdicts.md`, `fixtures/`, `README.md`, `SHA256SUMS`).
- `field-check/`: the #172 fold (`release_gate.py`, `test_release_gate.py`, `mutants.py`, `mutants_output.txt`, `demo.py`, `verdicts.md`, `reflection.md`, `fixtures/`, `README.md`, `SHA256SUMS`).

Implementation is complete; verification is the review's step.
