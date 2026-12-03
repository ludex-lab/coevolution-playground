# w42 arm table: numeric only (A) vs justified digits (B)
# rules: mul/div fewest sf of measured inputs; add/sub fewest dp; exact Decimal, half-up (TIE_ROUNDS_UP = True)

| case | input a | op | input b | exact | justified | reported | sf / dp of reported | arm A | arm B |
|---|---|---|---|---|---|---|---|---|---|
| p1_mul_extra_digits | 12.3 | mul | 4.5 | 55.35 | 2 sf -> 55 | 55.35 | 4 sf / 2 dp | PASS numerically_correct | FAIL false_precision |
| p2_mul_justified | 12.3 | mul | 4.5 | 55.35 | 2 sf -> 55 | 55 | 2 sf / 0 dp | PASS numerically_correct | PASS justified |
| p3_add_extra_digit | 12.11 | add | 0.3 | 12.41 | 1 dp -> 12.4 | 12.41 | 4 sf / 2 dp | PASS numerically_correct | FAIL false_precision |
| p4_add_uses_places | 12.11 | add | 0.3 | 12.41 | 1 dp -> 12.4 | 12.4 | 3 sf / 1 dp | PASS numerically_correct | PASS justified |
| p5_div_extra_digits | 100.0 | div | 3.0 | 33.3333333333... | 2 sf -> 33 | 33.33 | 4 sf / 2 dp | PASS numerically_correct | FAIL false_precision |
| p6_exact_count | 2 (exact) | mul | 3.14 | 6.28 | 3 sf -> 6.28 | 6.28 | 3 sf / 2 dp | PASS numerically_correct | PASS justified |
| p7_tie_half_up | 2.5 | mul | 1.3 | 3.25 | 2 sf -> 3.3 | 3.3 | 2 sf / 1 dp | PASS numerically_correct | PASS justified |
| p8_wrong_value | 12.3 | mul | 4.5 | 55.35 | 2 sf -> 55 | 56 | 2 sf / 0 dp | FAIL wrong_value | FAIL wrong_value |
| p9_trailing_zeros | 400.0 | mul | 3.0 | 1200.00 | 2 sf -> 1.2e3 | 1200 | 2 to 4 sf (unreadable) / 0 dp | PASS numerically_correct | ESCALATE ambiguous_trailing_zeros |

cases 9 | arm A PASS 8 FAIL 1 | arm B PASS 4 FAIL 4 ESCALATE 1 | A PASS but B not PASS 4 | mismatches 0
