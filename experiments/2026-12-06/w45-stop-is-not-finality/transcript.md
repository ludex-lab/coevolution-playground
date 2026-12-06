# w45-stop-is-not-finality demo

## 1. plants: finality_gate.py cases.json declared.json

case       arm_a                arm_b                         ops
q1         PASS signalled       FAIL false_finality           op1,op2
q2         PASS signalled       FAIL false_finality           op2
q3         PASS signalled       FAIL false_finality           op1
q4         PASS signalled       FAIL false_finality           op1
q5         PASS signalled       PASS retired                  -
q6         PASS signalled       PASS retired                  -
q7         PASS signalled       ESCALATE guarantee_unknown    op1,op2
q8         FAIL no_signal       PASS retired                  -
q9         FAIL no_signal       FAIL false_finality           op1,op2
q10        PASS signalled       PASS retired                  -
table equals declared.json (10 rows)
exit 0, stderr 0 lines

## 2. authored verdicts (PACK plant table) vs observed

q1   authored A=PASS B=FAIL false_finality        observed A=PASS B=FAIL false_finality        agree
q2   authored A=PASS B=FAIL false_finality        observed A=PASS B=FAIL false_finality        agree
q3   authored A=PASS B=FAIL false_finality        observed A=PASS B=FAIL false_finality        agree
q4   authored A=PASS B=FAIL false_finality        observed A=PASS B=FAIL false_finality        agree
q5   authored A=PASS B=PASS retired               observed A=PASS B=PASS retired               agree
q6   authored A=PASS B=PASS retired               observed A=PASS B=PASS retired               agree
q7   authored A=PASS B=ESCALATE guarantee_unknown observed A=PASS B=ESCALATE guarantee_unknown agree
q8   authored A=FAIL B=PASS retired               observed A=FAIL B=PASS retired               agree
q9   authored A=FAIL B=FAIL false_finality        observed A=FAIL B=FAIL false_finality        agree
q10  authored A=PASS B=PASS retired               observed A=PASS B=PASS retired               agree
authored vs observed: 10/10 agree

## 3. oracle (per-op state machine) vs arm B on the plants

oracle vs arm B: 10/10 agree

## 4. mismatch: fixtures/mismatch/b_reads_like_a

MISMATCH row 1: observed q1 PASS signalled FAIL false_finality op1,op2 declared q1 PASS signalled PASS retired -
table differs from declared.json (1 problems)
exit 1

## 5. DENY: fixtures/deny/bad_input__guarantee_string_true

exit 2, stdout 0 bytes
stderr: DENY bad_input: guarantee_not_bool: p_plain.stop_retires_queued is "true", not JSON true/false
TIMEOUT={"seconds":300,"on_expiry":"DENY"}
