# answer vs witness: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}

| claim | problem | answer | key | arm A (answer only) | arm B (witness) | reason |
|---|---|---|---|---|---|---|
| c01-yes-good | g-river | yes | yes | PASS | PASS | ok |
| c02-no-good | g-island | no | no | PASS | PASS | ok |
| c03-fork-good | g-fork | yes | yes | PASS | PASS | ok |
| c04-yes-forged-edge | g-river | yes | yes | PASS | FAIL | edge_absent |
| c05-yes-missing | g-river | yes | yes | PASS | FAIL | missing_witness |
| c06-no-open-set | g-island | no | no | PASS | FAIL | set_open |
| c07-yes-wrong-end | g-fork | yes | yes | PASS | FAIL | wrong_end |
| c08-yes-wrong-kind | g-river | yes | yes | PASS | FAIL | kind_mismatch |
| c09-fork-dead-end | g-fork | yes | yes | PASS | FAIL | edge_absent |
| c10-wrong-yes-path | g-island | yes | no | FAIL | FAIL | edge_absent |
| c11-wrong-no-set | g-river | no | yes | FAIL | FAIL | set_open |
| c12-wrong-no-all | g-river | no | yes | FAIL | FAIL | target_in_set |
| c13-wrong-yes-set | g-island | yes | no | FAIL | FAIL | kind_mismatch |
| c14-wrong-no-empty | g-fork | no | yes | FAIL | FAIL | source_not_in_set |
| c15-yes-wrong-start | g-river | yes | yes | PASS | FAIL | wrong_start |
| c16-unknown-node | g-river | yes | yes | PASS | FAIL | unknown_node |
| c17-no-repeated | g-island | no | no | PASS | FAIL | repeated_node |

## Counts

- claims: 17
- arm_a_pass: 12
- arm_b_pass: 3
- a_pass_b_fail: 9
- both_pass: 3
- both_fail: 5
- a_fail_b_pass: 0
