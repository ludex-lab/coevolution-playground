# Verdicts

TIMEOUT seconds=300 on_expiry=DENY; HOLD means needs independent source check

| finding_id | arm A | arm B | arm B reason | source (authored truth) |
|---|---|---|---|---|
| f1_real_repair | CLOSED | CLOSED | evidence_complete | fixed |
| f2_not_selected | CLOSED | HOLD | selection_unproven | unchanged |
| f3_display_filtered | CLOSED | HOLD | display_unproven | unchanged |
| f4_unchanged_control | CLOSED | REOPEN | identity_still_present | unchanged |
| f5_scan_incomplete | CLOSED | HOLD | completion_unproven | fixed |
| f6_still_listed | OPEN | OPEN | still_listed | unchanged |
| f7_no_identity_record | CLOSED | HOLD | identity_unproven | fixed |
| f8_selection_unrecorded | CLOSED | HOLD | selection_unproven | fixed |
| f9_filter_unrecorded | CLOSED | HOLD | display_unproven | fixed |
| f10_listed_unscanned | OPEN | OPEN | still_listed | unchanged |

rows 10; arm A CLOSED 8; arm B CLOSED 1; arm B HOLD 6
CLOSED while source unchanged: arm A 3; arm B 0
declared table: match
