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
