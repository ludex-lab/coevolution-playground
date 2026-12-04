"""Reference oracle for arm B, written separately from the gate.

It never loads the gate module. It states the closing rule as data: a list of
evidence requirements, each with the one value that counts as proof. The
first requirement without proof names the outcome. Identity tracking is
tri-state: proof of absence closes, proof of presence reopens, no record holds.
"""

EVIDENCE = (
    ("file_selected", True, "selection_unproven"),
    ("scan_completed", True, "completion_unproven"),
    ("display_filter_hides", False, "display_unproven"),
)
IDENTITY_OUTCOME = {
    "gone": ("CLOSED", "evidence_complete"),
    "present": ("REOPEN", "identity_still_present"),
}


def expected_b(row):
    if row["after_report_lists"] is True:
        return ("OPEN", "still_listed")
    missing = [reason for field, proof, reason in EVIDENCE
               if not (row[field] is proof)]
    if missing:
        return ("HOLD", missing[0])
    return IDENTITY_OUTCOME.get(row["identity_tracked"], ("HOLD", "identity_unproven"))


def expected_a(row):
    return "OPEN" if row["after_report_lists"] is True else "CLOSED"
