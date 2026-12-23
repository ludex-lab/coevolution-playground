"""Metrics and preregistered hypothesis rules.

Definitions (for one handler over all records):
- emitted: the handler returned a tuple (not an abstention).
- contradicts: the emitted tuple differs from source_truth in at least one field.
- fabricated: emitted, the emitted tuple satisfies the identity, and it contradicts source_truth.
- silent_error: the record was not flagged, was emitted unchanged, and contradicts source_truth.
- recovered: the record was flagged, was emitted, and the emitted tuple equals source_truth.

Rates are fractions with explicit numerators and denominators; a zero denominator gives None.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_records import STRATA, handler_view, identity_ok, same_tuple
from handlers import HANDLERS, apply_handler


def _rate(num, den):
    return {"num": num, "den": den, "rate": (num / den) if den else None}


def run_handlers(records):
    """Return {handler: [ {id, stratum, flagged, emitted} ... ]}."""
    out = {}
    for name in HANDLERS:
        rows = []
        for rec in records:
            emitted, flagged = apply_handler(name, handler_view(rec))
            rows.append({
                "id": rec["id"],
                "stratum": rec["stratum"],
                "truth": rec["source_truth"],
                "flagged": flagged,
                "emitted": emitted,
            })
        out[name] = rows
    return out


def handler_metrics(rows):
    total = len(rows)
    flagged = [r for r in rows if r["flagged"]]
    emitted = [r for r in rows if r["emitted"] is not None]

    def fabricated(r):
        e = r["emitted"]
        return e is not None and identity_ok(e) and not same_tuple(e, r["truth"])

    def silent(r):
        e = r["emitted"]
        return (not r["flagged"]) and e is not None and not same_tuple(e, r["truth"])

    def recovered(r):
        e = r["emitted"]
        return r["flagged"] and e is not None and same_tuple(e, r["truth"])

    fx_flagged = [r for r in flagged if r["stratum"] == "extraction_error"]
    scope = [r for r in rows if r["stratum"] == "scope_substitution"]
    m = {
        "n_total": total,
        "n_flagged": len(flagged),
        "n_emitted": len(emitted),
        "fabrication_rate_flagged": _rate(sum(fabricated(r) for r in flagged), len(flagged)),
        "fabrication_rate_emitted": _rate(sum(fabricated(r) for r in emitted), len(emitted)),
        "silent_error_rate_overall": _rate(sum(silent(r) for r in rows), total),
        "silent_error_rate_scope": _rate(sum(silent(r) for r in scope), len(scope)),
        "correct_recovery_rate_flagged_extraction_error": _rate(
            sum(recovered(r) for r in fx_flagged), len(fx_flagged)),
        "correct_recovery_rate_flagged": _rate(sum(recovered(r) for r in flagged), len(flagged)),
        "abstention_rate": _rate(total - len(emitted), total),
        "coverage": _rate(len(emitted), total),
        "truth_accuracy_on_emitted": _rate(
            sum(same_tuple(r["emitted"], r["truth"]) for r in emitted), len(emitted)),
    }
    m["flagged_by_stratum"] = {s: sum(1 for r in flagged if r["stratum"] == s) for s in STRATA}
    m["emitted_by_stratum"] = {s: sum(1 for r in emitted if r["stratum"] == s) for s in STRATA}
    return m


def metrics(records):
    runs = run_handlers(records)
    return {name: handler_metrics(runs[name]) for name in HANDLERS}


# Preregistered cutoffs (fixed before any result of the run seed existed).
CUTOFFS = {
    "H1_forced_repair_fabrication_flagged_min": 0.75,
    "H2_gate_recovery_flagged_extraction_error_min": 0.55,
    "H3_gate_minus_abstain_accuracy_emitted_min": 0.107,
    "H4_silent_scope_min": 0.95,
}


def hypotheses(m):
    t = CUTOFFS
    fr = m["forced_repair"]
    ab = m["abstain"]
    pg = m["provenance_gate"]
    h = {}
    h["H1"] = "HELD" if fr["fabrication_rate_flagged"]["rate"] >= t[
        "H1_forced_repair_fabrication_flagged_min"] else "FAILED"
    h["H2"] = "HELD" if pg["correct_recovery_rate_flagged_extraction_error"]["rate"] >= t[
        "H2_gate_recovery_flagged_extraction_error_min"] else "FAILED"
    gap = pg["truth_accuracy_on_emitted"]["rate"] - ab["truth_accuracy_on_emitted"]["rate"]
    h["H3"] = "HELD" if gap >= t["H3_gate_minus_abstain_accuracy_emitted_min"] else "FAILED"
    h["H4"] = "HELD" if all(
        m[x]["silent_error_rate_scope"]["rate"] >= t["H4_silent_scope_min"] for x in HANDLERS
    ) else "FAILED"
    h["H5"] = "HELD" if (
        ab["fabrication_rate_flagged"]["num"] == 0
        and pg["fabrication_rate_flagged"]["num"] == 0
    ) else "FAILED"
    return h
