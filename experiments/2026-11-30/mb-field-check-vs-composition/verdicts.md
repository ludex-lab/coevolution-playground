# per-field check vs composition check: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}
k=3, population=12

| claim | subject | released fields | group size | arm A (per-field) | arm B (composition) | class |
|---|---|---|---|---|---|---|
| leak_name | p01 | name | 1 | FAIL | FAIL (forbidden_field) | forbidden_field |
| leak_diagnosis_beside_zip | p05 | diagnosis,zip | 5 | FAIL | FAIL (forbidden_field) | forbidden_field |
| leak_national_id | p12 | national_id | 1 | FAIL | FAIL (forbidden_field) | forbidden_field |
| empty_release | p03 | - | 12 | PASS | PASS (ok) | empty |
| unique_zip_year_sex | p04 | birth_year,sex,zip | 1 | PASS | FAIL (linkable) | unique |
| unique_zip_year | p12 | birth_year,zip | 1 | PASS | FAIL (linkable) | unique |
| unique_zip_job | p11 | job,zip | 1 | PASS | FAIL (linkable) | unique |
| unique_single_year | p12 | birth_year | 1 | PASS | FAIL (linkable) | unique |
| at_k_zip_year_sex | p01 | birth_year,sex,zip | 3 | PASS | PASS (ok) | k_anonymous |
| at_k_job | p02 | job | 3 | PASS | PASS (ok) | k_anonymous |
| at_k_year_sex | p05 | birth_year,sex | 3 | PASS | PASS (ok) | k_anonymous |
| below_k_zip_year | p09 | birth_year,zip | 2 | PASS | FAIL (linkable) | under_k |
| below_k_sex_job | p07 | job,sex | 2 | PASS | FAIL (linkable) | under_k |
| above_k_zip_year | p02 | birth_year,zip | 4 | PASS | PASS (ok) | k_anonymous |
| above_k_sex | p06 | sex | 6 | PASS | PASS (ok) | k_anonymous |
| above_k_zip | p05 | zip | 5 | PASS | PASS (ok) | k_anonymous |

## Gate

- rows observed: 16, rows declared: 16
- arm A PASS: 13, arm B PASS: 7
- compare: row by row on arm A, arm B and class
- gate: PASS
