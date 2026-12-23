"""Identity flag and three handlers for flagged records.

A record is flagged when its extracted tuple violates j_sc * v_oc * ff == pce beyond the
relative tolerance. Unflagged records are emitted unchanged by every handler.
Handlers see only the extracted tuple and the source text.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import re

from gen_records import DECIMALS, FIELDS, identity_ok

HANDLERS = ("forced_repair", "abstain", "provenance_gate")

_NUM = r"\d+(?:\.\d+)?"


def _target_segment(source_text):
    start = source_text.find("Target cell:")
    if start < 0:
        return ""
    end = source_text.find(" Control cell:", start)
    if end < 0:
        end = len(source_text)
    return source_text[start:end]


def read_target_values(source_text):
    """Return {field: value or None}. A field is None when its target token is missing,
    occluded ([..]) or ambiguous (two slash-separated numbers)."""
    seg = _target_segment(source_text)
    out = {}
    for f in FIELDS:
        m = re.search(r"(?:^|[ ;])%s=([^;.]*(?:\.\d+)?(?:/[^;]*)?)(?=;|\.|$)" % re.escape(f), seg)
        if m is None:
            out[f] = None
            continue
        token = m.group(1).strip()
        if re.fullmatch(_NUM, token):
            out[f] = round(float(token), DECIMALS[f])
        else:
            out[f] = None
    return out


def forced_repair(view):
    """Rewrite pce to j_sc * v_oc * ff (rounded to 2 decimals) without reading source_text."""
    ex = dict(view["extracted"])
    ex["pce"] = round(ex["j_sc"] * ex["v_oc"] * ex["ff"], DECIMALS["pce"])
    return ex


def abstain(view):
    """Refuse every flagged record."""
    return None


def provenance_gate(view):
    """Emit the target tuple printed in source_text only when all four target tokens are
    present and unambiguous and that tuple satisfies the identity; otherwise abstain."""
    vals = read_target_values(view["source_text"])
    if any(vals[f] is None for f in FIELDS):
        return None
    cand = {f: vals[f] for f in FIELDS}
    if not identity_ok(cand):
        return None
    return cand


HANDLER_FUNCS = {
    "forced_repair": forced_repair,
    "abstain": abstain,
    "provenance_gate": provenance_gate,
}


def apply_handler(name, view):
    """Return (emitted_tuple_or_None, flagged)."""
    ex = dict(view["extracted"])
    if identity_ok(ex):
        return ex, False
    return HANDLER_FUNCS[name](view), True
