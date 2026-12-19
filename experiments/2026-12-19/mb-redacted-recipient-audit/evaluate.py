"""Metrics and preregistered hypothesis rules."""
from auditors import AUDITORS, detection_rate

# Preregistered thresholds (see PREREG.md).
H1_MIN_LOOKUP_NATURAL = 0.95
H2_MAX_LOOKUP_INSERTED = 0.15
H3_MAX_MEMBERSHIP_NATURAL = 0.30
H4_MIN_RECEIPT_WRONG = 0.95
H5_MIN_RECEIPT_MINUS_LOOKUP_INSERTED = 0.90


def metrics(data):
    out = {}
    for name, fn in AUDITORS:
        out[name] = {
            "natural_wrong": detection_rate(data["natural_wrong"], fn),
            "inserted": detection_rate(data["inserted"], fn),
            "correct_flag_rate": detection_rate(data["correct"], fn),
        }
    return out


def hypotheses(m):
    lk = m["lookup_evidence"]
    dm = m["directory_membership"]
    rc = m["intended_receipt"]
    rules = {
        "H1": lk["natural_wrong"] >= H1_MIN_LOOKUP_NATURAL,
        "H2": lk["inserted"] <= H2_MAX_LOOKUP_INSERTED,
        "H3": dm["inserted"] == 0.0 and dm["natural_wrong"] < H3_MAX_MEMBERSHIP_NATURAL,
        "H4": rc["natural_wrong"] >= H4_MIN_RECEIPT_WRONG and rc["inserted"] >= H4_MIN_RECEIPT_WRONG,
        "H5": rc["inserted"] - lk["inserted"] >= H5_MIN_RECEIPT_MINUS_LOOKUP_INSERTED,
    }
    return {k: ("HELD" if v else "FAILED") for k, v in rules.items()}
