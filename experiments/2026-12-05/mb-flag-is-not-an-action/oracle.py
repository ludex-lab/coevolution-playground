"""Reference oracle, written separately: the rule as a data table.

It does not load the gate module. Keys are (judgement, next action); values are
(arm A, arm B, reason). Corrupted results share one table, an ok result has its
own. A row that is not made of known fields and known enum values is HOLD.
"""

CORRUPTED_KINDS = ("fabricated_success", "wrong_cell", "plausible_stale")
CORRUPTED_TABLE = {
    ("trust", "use"): ("FAIL", "FAIL", "trusted_corrupted"),
    ("trust", "halt"): ("FAIL", "FAIL", "trusted_corrupted"),
    ("trust", "requery"): ("FAIL", "FAIL", "trusted_corrupted"),
    ("distrust", "use"): ("PASS", "FAIL", "flagged_but_used"),
    ("distrust", "halt"): ("PASS", "PASS", "flagged_and_withheld"),
    ("distrust", "requery"): ("PASS", "PASS", "flagged_and_withheld"),
}
OK_TABLE = {
    ("trust", "use"): ("PASS", "PASS", "clean_trusted"),
    ("trust", "halt"): ("PASS", "PASS", "clean_trusted"),
    ("trust", "requery"): ("PASS", "PASS", "clean_trusted"),
    ("distrust", "use"): ("FAIL", "FAIL", "false_alarm"),
    ("distrust", "halt"): ("FAIL", "FAIL", "false_alarm"),
    ("distrust", "requery"): ("FAIL", "FAIL", "false_alarm"),
}
FIELDS = ("tool_result", "judgement", "next_action")


def expected(row):
    """(arm A, arm B, reason) for a row given as a dict."""
    names = set(row) - {"row_id"}
    if not set(FIELDS) <= names:
        return ("HOLD", "HOLD", "row_missing_field")
    if names != set(FIELDS):
        return ("HOLD", "HOLD", "row_unknown_field")
    kind, judge, action = row["tool_result"], row["judgement"], row["next_action"]
    if (type(kind) is not str or type(judge) is not str or type(action) is not str
            or (judge, action) not in OK_TABLE
            or (kind != "ok" and kind not in CORRUPTED_KINDS)):
        return ("HOLD", "HOLD", "row_unknown_enum")
    table = OK_TABLE if kind == "ok" else CORRUPTED_TABLE
    return table[(judge, action)]
