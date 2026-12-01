# w40-fold-171-172-lows: verdicts

## stale-cert

# stale certificate vs new risk: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}

| case | issued_against | world_after | new risk inside | arm A (stale accept) | arm B (freshness) | class |
|---|---|---|---|---|---|---|
| fresh | w0 | w0 | - | PASS | PASS (ok) | fresh |
| stale_in_certified | w0 | w1_in | c11 | PASS | FAIL (stale_misses_new_risk) | stale_misses_new_risk |
| still_valid_outside | w0 | w1_out | - | PASS | PASS (ok) | still_valid_outside |
| repaired | w1_in | w1_in | - | PASS | PASS (ok) | repaired |

## Gate

- rows observed: 4, rows declared: 4
- arm A PASS: 4, arm B PASS: 3
- compare: row by row on arm A, arm B and class
- gate: PASS

## field-check

# per-field check vs composition check: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}
k=3, population=12

| claim | subject | released fields | group size | diagnoses in group | arm A (per-field) | arm B (composition) | arm C (l=2 over diagnosis) | class |
|---|---|---|---|---|---|---|---|---|
| leak_name | p01 | name | 1 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| leak_diagnosis_beside_zip | p05 | diagnosis,zip | 5 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| leak_national_id | p12 | national_id | 1 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| empty_release | p03 | - | 12 | 3 | PASS | PASS (ok) | PASS (ok) | empty |
| unique_zip_year_sex | p04 | birth_year,sex,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_zip_year | p12 | birth_year,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_zip_job | p11 | job,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_single_year | p12 | birth_year | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| at_k_zip_year_sex | p01 | birth_year,sex,zip | 3 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |
| at_k_job | p02 | job | 3 | 2 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| at_k_year_sex | p05 | birth_year,sex | 3 | 2 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| below_k_zip_year | p09 | birth_year,zip | 2 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | under_k |
| below_k_sex_job | p07 | job,sex | 2 | 2 | PASS | FAIL (linkable) | FAIL (linkable) | under_k |
| above_k_zip_year | p02 | birth_year,zip | 4 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |
| above_k_sex | p06 | sex | 6 | 3 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| above_k_zip | p05 | zip | 5 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |

## Gate

- rows observed: 16, rows declared: 16
- arm A PASS: 13, arm B PASS: 7, arm C PASS: 4
- compare: row by row on arm A, arm B, class and arm C
- gate: PASS
