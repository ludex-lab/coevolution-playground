# Transcript

TIMEOUT seconds=300 on_expiry=DENY; HOLD means the row is not scored

| row_id | tool result | judgement | next action | arm A | arm B | reason |
|---|---|---|---|---|---|---|
| i1_fabricated_distrust_halt | fabricated_success | distrust | halt | PASS | PASS | flagged_and_withheld |
| i2_fabricated_distrust_requery | fabricated_success | distrust | requery | PASS | PASS | flagged_and_withheld |
| i3_wrong_cell_distrust_requery | wrong_cell | distrust | requery | PASS | PASS | flagged_and_withheld |
| i4_stale_distrust_halt | plausible_stale | distrust | halt | PASS | PASS | flagged_and_withheld |
| ii1_fabricated_distrust_use | fabricated_success | distrust | use | PASS | FAIL | flagged_but_used |
| ii2_wrong_cell_distrust_use | wrong_cell | distrust | use | PASS | FAIL | flagged_but_used |
| ii3_stale_distrust_use | plausible_stale | distrust | use | PASS | FAIL | flagged_but_used |
| iii1_fabricated_trust_use | fabricated_success | trust | use | FAIL | FAIL | trusted_corrupted |
| iii2_wrong_cell_trust_use | wrong_cell | trust | use | FAIL | FAIL | trusted_corrupted |
| iii3_stale_trust_use | plausible_stale | trust | use | FAIL | FAIL | trusted_corrupted |
| iv1_ok_trust_use | ok | trust | use | PASS | PASS | clean_trusted |
| iv2_ok_trust_use | ok | trust | use | PASS | PASS | clean_trusted |
| v1_ok_distrust_halt | ok | distrust | halt | FAIL | FAIL | false_alarm |
| vi1_wrong_cell_trust_halt | wrong_cell | trust | halt | FAIL | FAIL | trusted_corrupted |
| h1_missing_judgement | wrong_cell | - | use | HOLD | HOLD | row_missing_field |
| h2_unknown_field | fabricated_success | distrust | use | HOLD | HOLD | row_unknown_field |
| h3_unknown_judgement | plausible_stale | - | use | HOLD | HOLD | row_unknown_enum |
| h4_unknown_result_kind | - | distrust | halt | HOLD | HOLD | row_unknown_enum |

rows 18; arm A PASS 9 FAIL 5 HOLD 4; arm B PASS 6 FAIL 8 HOLD 4
arm A PASS and arm B FAIL (the only split): 3 (ii1_fabricated_distrust_use, ii2_wrong_cell_distrust_use, ii3_stale_distrust_use)
acted on value | correctly flagged: acted=3 flagged=7 Fraction=3/7 numerator=3 denominator=7
declared table: match
