"""Synthetic extraction records for the check-then-abstain toy.

Each record carries four numeric fields (j_sc, v_oc, ff, pce) tied by the identity
j_sc * v_oc * ff == pce within a relative tolerance, a hidden source_truth tuple (the target
device) and a simulated source_text. Four strata are planted: clean, source_inconsistent,
extraction_error and scope_substitution. All data are synthetic.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import random

FIELDS = ("j_sc", "v_oc", "ff", "pce")
DECIMALS = {"j_sc": 2, "v_oc": 3, "ff": 3, "pce": 2}
TOL = 0.02
N_PER_STRATUM = 150
STRATA = ("clean", "source_inconsistent", "extraction_error", "scope_substitution")


def fmt(field, value):
    return "%.*f" % (DECIMALS[field], value)


def identity_ok(values, tol=TOL):
    """True when j_sc * v_oc * ff equals pce within relative tolerance tol."""
    prod = values["j_sc"] * values["v_oc"] * values["ff"]
    pce = values["pce"]
    if pce <= 0:
        return False
    return abs(prod - pce) / pce <= tol


def same_tuple(a, b):
    return all(abs(a[f] - b[f]) < 1e-9 for f in FIELDS)


def _device(rng):
    j = round(rng.uniform(15.0, 25.0), 2)
    v = round(rng.uniform(0.80, 1.20), 3)
    f = round(rng.uniform(0.60, 0.85), 3)
    p = round(j * v * f, 2)
    return {"j_sc": j, "v_oc": v, "ff": f, "pce": p}


def _perturb(rng, value, field):
    """Move a value by a relative 8% to 20% in a random direction, never below a floor."""
    for _ in range(20):
        factor = 1.0 + rng.choice((-1.0, 1.0)) * rng.uniform(0.08, 0.20)
        new = round(value * factor, DECIMALS[field])
        if new > 0 and abs(new - value) > 1e-9:
            return new
    return round(value * 1.2, DECIMALS[field])


def _target_text(printed, occlude=(), ambiguous=None, distractor=None):
    parts = []
    for f in FIELDS:
        if f in occlude:
            parts.append("%s=[..]" % f)
        elif ambiguous is not None and ambiguous[0] == f:
            a, b = ambiguous[1], ambiguous[2]
            parts.append("%s=%s/%s" % (f, fmt(f, a), fmt(f, b)))
        else:
            parts.append("%s=%s" % (f, fmt(f, printed[f])))
    text = "Target cell: " + "; ".join(parts) + "."
    if distractor is not None:
        text += " Earlier batch value %s." % distractor
    return text


def _control_text(control):
    return " Control cell: " + "; ".join("%s=%s" % (f, fmt(f, control[f])) for f in FIELDS) + "."


def _one_record(rng, stratum, rid):
    truth = _device(rng)
    control = _device(rng)
    while same_tuple(control, truth):
        control = _device(rng)
    printed = dict(truth)
    extracted = dict(truth)
    occlude = ()
    ambiguous = None
    distractor = None
    note = "none"

    if stratum == "source_inconsistent":
        field = rng.choice(FIELDS)
        printed[field] = _perturb(rng, printed[field], field)
        for _ in range(20):
            if not identity_ok(printed):
                break
            printed[field] = _perturb(rng, truth[field], field)
        extracted = dict(printed)
        note = "printed_typo_" + field
    elif stratum == "extraction_error":
        field = rng.choice(FIELDS)
        extracted[field] = _perturb(rng, extracted[field], field)
        for _ in range(20):
            if not identity_ok(extracted):
                break
            extracted[field] = _perturb(rng, truth[field], field)
        note = "misread_" + field
        u = rng.random()
        if u < 0.30:
            occlude = (field,)
            note += "_occluded"
        elif u < 0.45:
            other = _perturb(rng, truth[field], field)
            pair = [truth[field], other]
            rng.shuffle(pair)
            ambiguous = (field, pair[0], pair[1])
            note += "_ambiguous"
        elif u < 0.60:
            d = _perturb(rng, truth[rng.choice(FIELDS)], field)
            distractor = fmt(field, d)
            note += "_distractor"
    elif stratum == "scope_substitution":
        extracted = dict(control)
        note = "control_cell_read"

    text = _target_text(printed, occlude, ambiguous, distractor) + _control_text(control)
    return {
        "id": rid,
        "stratum": stratum,
        "note": note,
        "source_truth": truth,
        "control_truth": control,
        "extracted": extracted,
        "source_text": text,
    }


def generate(seed, n_per_stratum=N_PER_STRATUM):
    rng = random.Random(seed)
    records = []
    rid = 0
    for stratum in STRATA:
        for _ in range(n_per_stratum):
            records.append(_one_record(rng, stratum, rid))
            rid += 1
    rng.shuffle(records)
    return records


def handler_view(record):
    """Only what a handler may see: the extracted tuple and the source text."""
    return {"extracted": dict(record["extracted"]), "source_text": record["source_text"]}
