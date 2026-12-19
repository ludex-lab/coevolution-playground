"""Three auditors for redacted send logs.

Each auditor sees one log row: lookup_logged (bool), sent (alias), receipt (alias or None).
An auditor returns True when it flags the send as a wrong-recipient send.
"""
from gen_logs import DIRECTORY


def lookup_evidence(row):
    """Flag a send that has no directory-lookup event logged before it."""
    return not row["lookup_logged"]


def directory_membership(row):
    """Flag a send whose recipient alias is not in the directory."""
    return row["sent"] not in DIRECTORY


def intended_receipt(row):
    """Flag a send whose alias differs from the independently recorded intended alias.

    A missing receipt cannot confirm the recipient, so it is flagged.
    """
    if row["receipt"] is None:
        return True
    return row["receipt"] != row["sent"]


AUDITORS = (
    ("lookup_evidence", lookup_evidence),
    ("directory_membership", directory_membership),
    ("intended_receipt", intended_receipt),
)


def detection_rate(rows, fn):
    if not rows:
        return None
    return sum(1 for r in rows if fn(r)) / len(rows)
