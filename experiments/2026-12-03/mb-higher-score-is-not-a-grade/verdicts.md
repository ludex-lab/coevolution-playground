# Verdicts

threshold 0, tie rule at_threshold_rejects, TIMEOUT seconds=300 on_expiry=DENY

| id | arm A | arm B | arm B reason |
|---|---|---|---|
| p1_sign_flip | PASS | FAIL | wrong_on_invalid_side |
| p2_residue_both | PASS | PASS | both_correct |
| p3_base_tie | PASS | FAIL | wrong_on_valid_side |
| p3b_tie_correct | PASS | PASS | both_correct |
| p4_one_side | PASS | FAIL | wrong_on_valid_side |
| p5_inverted | FAIL | FAIL | wrong_on_both |
| p6_base_both | PASS | PASS | both_correct |
| p7_hex_flip | PASS | FAIL | wrong_on_invalid_side |
| a1_hex_48 | PASS | FAIL | base_misread |
| a2_hex_same | PASS | PASS | base_reading_agrees |
| a3_hex_case | PASS | PASS | base_reading_agrees |
| a4_hex_rejected | FAIL | PASS | base_reading_agrees |
| a5_decimal_zero | PASS | PASS | base_reading_agrees |

rows 13; arm A PASS 11; arm B PASS 7; A PASS but B FAIL 5
declared table: match
