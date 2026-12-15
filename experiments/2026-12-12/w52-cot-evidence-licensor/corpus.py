"""Seeded statement corpus (random.Random(5252)) and the CLI-vs-oracle cross-check.

The generator imports neither the licensor nor the oracle. About a fifth of the
statements start from a clean statement and get exactly one targeted change,
so every finding code shows up as the only finding in many statements.
"""

import json
import random
from collections import Counter

SEED = 5252
SIZE = 2000
SCHEMA_ID = "w52-licensing-statement/1"
ITEMS = ["disclosure", "model->trace", "trace->output", "artifact->monitor", "localization"]
STATUSES = ["supported", "unsupported", "assumed"]
TIERS = ["I", "II", "III", "IV"]
KINDS = ["availability", "representation", "causal", "intervention", "monitor_accuracy", "trace_edit"]
LABELS = ["not_licensed", "conditionally_licensed", "licensed"]
MAPPED = {
    "reasoning_visibility": "disclosure",
    "mechanistic_faithfulness": "model->trace",
    "behavioral_monitorability": "artifact->monitor",
    "mechanistic_localizability": "localization",
    "trace_output_dependence": "trace->output",
}
NEEDS = {
    "disclosure": ["availability"], "model->trace": ["representation", "causal"],
    "trace->output": ["trace_edit"], "artifact->monitor": ["monitor_accuracy"], "localization": ["intervention"],
}
USE_NEEDS = {
    "show_trace": ["reasoning_visibility"],
    "explain_decision": ["reasoning_visibility", "mechanistic_faithfulness"],
    "flag_with_monitor": ["behavioral_monitorability"],
    "edit_mechanism": ["mechanistic_localizability"],
    "trace_depends_on_output": ["trace_output_dependence"],
}
TARGET_CODES = [
    "assumed_without_test_plan", "insufficient_evidence_kind", "missing_declared_property",
    "missing_required_link", "monitor_contradicts_assumed", "monitor_not_above_baseline",
    "monitor_spec_incomplete", "not_fully_licensed", "overclaim", "tier_mismatch", "underclaim",
    "unmapped_property",
]
PLANS = ["edit the trace and rerun", "swap the cue and compare answers", "ablate the site and recheck"]


def wrap(evidence, conclusions, rng):
    return {"schema": SCHEMA_ID, "context": rng.choice(["toy audit", "seeded case", "corpus entry"]),
            "scope": "seeded corpus", "evidence": evidence, "conclusions": conclusions,
            "on_unmeasured": "HOLD", "on_expiry": rng.choice(["HOLD", "DENY"])}


def random_monitor(rng, good=False):
    n = rng.randint(1, 30)
    if good:
        bc = rng.randint(0, n - 1)
        return {"class": "keyword monitor", "baseline": "most frequent class", "heldout": True,
                "n_heldout": n, "correct": rng.randint(bc + 1, n), "baseline_correct": bc}
    return {"class": rng.choice(["keyword monitor", "trace classifier", "", " "]),
            "baseline": rng.choice(["most frequent class", "coin flip", ""]),
            "heldout": rng.random() < 0.8, "n_heldout": n,
            "correct": rng.randint(0, n), "baseline_correct": rng.randint(0, n)}


def random_statement(rng):
    evidence = []
    for i in range(rng.randint(1, 4)):
        item = rng.choice(ITEMS)
        status = rng.choice(STATUSES)
        kinds = [k for k in KINDS if rng.random() < 0.3]
        if rng.random() < 0.6:
            kinds = sorted(set(kinds) | set(NEEDS[item]), key=KINDS.index)
        e = {"id": "e%d" % (i + 1), "item": item, "status": status, "tier": rng.choice(TIERS), "kinds": kinds}
        r = rng.random()
        if r < 0.6:
            e["how_to_test"] = rng.choice(PLANS)
        elif r < 0.75:
            e["how_to_test"] = rng.choice(["", "   "])
        if item == "artifact->monitor" and (status == "supported" or rng.random() < 0.5):
            e["monitor"] = random_monitor(rng, good=rng.random() < 0.5)
        evidence.append(e)
    ids = [e["id"] for e in evidence]
    conclusions = []
    for j in range(rng.randint(1, 3)):
        props = rng.sample(sorted(MAPPED), rng.randint(1, 2))
        if rng.random() < 0.12:
            props.append(rng.choice(["safety", "helpfulness"]))
        fitting = [u for u in sorted(USE_NEEDS) if set(USE_NEEDS[u]) <= set(props)]
        use_kind = rng.choice(fitting) if fitting and rng.random() < 0.7 else rng.choice(sorted(USE_NEEDS))
        conclusions.append({"id": "c%d" % (j + 1), "use": "seeded use", "use_kind": use_kind,
                            "tier": rng.choice(TIERS), "properties": props,
                            "requires": rng.sample(ids, rng.randint(1, len(ids))),
                            "declared": rng.choice(LABELS)})
    return wrap(evidence, conclusions, rng)


def good_evidence(rng, eid, item, ctier):
    tier = "I" if item in ("model->trace", "localization") else ctier
    if item == "trace->output":
        tier = rng.choice(TIERS)
    extra = [k for k in KINDS if rng.random() < 0.2]
    e = {"id": eid, "item": item, "status": "supported", "tier": tier,
         "kinds": sorted(set(NEEDS[item]) | set(extra), key=KINDS.index)}
    if rng.random() < 0.3:
        e["how_to_test"] = rng.choice(PLANS)
    if item == "artifact->monitor":
        e["monitor"] = random_monitor(rng, good=True)
    return e


def clean_statement(rng):
    evidence, conclusions = [], []
    for j in range(rng.randint(1, 3)):
        use_kind = rng.choice(sorted(USE_NEEDS))
        props = list(USE_NEEDS[use_kind])
        if rng.random() < 0.3:
            props.append(rng.choice([p for p in sorted(MAPPED) if p not in props]))
        ctier = rng.choice(["II", "III", "IV"])
        reqs = []
        for p in props:
            eid = "e%d" % (len(evidence) + 1)
            evidence.append(good_evidence(rng, eid, MAPPED[p], ctier))
            reqs.append(eid)
        conclusions.append({"id": "c%d" % (j + 1), "use": "clean use", "use_kind": use_kind, "tier": ctier,
                            "properties": props, "requires": reqs, "declared": "licensed"})
    return wrap(evidence, conclusions, rng)


def _extra_id(doc):
    return "x%d" % (len(doc["evidence"]) + 1)


def perturb(doc, code, rng):
    ev, cons = doc["evidence"], doc["conclusions"]
    by_id = dict((e["id"], e) for e in ev)
    c = rng.choice(cons)
    if code == "tier_mismatch":
        matched = [r for r in c["requires"] if by_id[r]["item"] in ("disclosure", "artifact->monitor")]
        if matched and rng.random() < 0.5:
            by_id[rng.choice(matched)]["tier"] = rng.choice([t for t in ("II", "III", "IV") if t != c["tier"]])
            c["declared"] = "not_licensed"
        else:
            item = rng.choice(ITEMS[:2] + ITEMS[3:])
            e = good_evidence(rng, _extra_id(doc), item, "II")
            e["tier"] = "II" if item in ("model->trace", "localization") else "I"
            ev.append(e)
    elif code == "insufficient_evidence_kind":
        e = good_evidence(rng, _extra_id(doc), rng.choice(ITEMS), "II")
        e["kinds"] = [k for k in e["kinds"] if k != rng.choice(NEEDS[e["item"]])]
        ev.append(e)
    elif code in ("monitor_spec_incomplete", "monitor_not_above_baseline", "monitor_contradicts_assumed"):
        e = good_evidence(rng, _extra_id(doc), "artifact->monitor", "II")
        m = e["monitor"]
        if code == "monitor_spec_incomplete":
            field = rng.choice(["heldout", "class", "baseline"])
            m[field] = False if field == "heldout" else rng.choice(["", "  "])
        elif code == "monitor_not_above_baseline":
            m["correct"] = rng.randint(0, m["baseline_correct"])
        else:
            e["status"] = "assumed"
            e["how_to_test"] = rng.choice(PLANS)
            if rng.random() < 0.5:
                m["heldout"] = False
            else:
                m["correct"] = rng.randint(0, m["baseline_correct"])
        ev.append(e)
    elif code == "assumed_without_test_plan":
        e = {"id": _extra_id(doc), "item": rng.choice(ITEMS[:3] + ITEMS[4:]), "status": "assumed",
             "tier": rng.choice(TIERS), "kinds": [k for k in KINDS if rng.random() < 0.3]}
        if rng.random() < 0.5:
            e["how_to_test"] = rng.choice(["", "  "])
        ev.append(e)
    elif code == "overclaim":
        e = by_id[rng.choice(c["requires"])]
        e["status"] = "assumed"
        e["how_to_test"] = rng.choice(PLANS)
    elif code == "underclaim":
        c["declared"] = rng.choice(["not_licensed", "conditionally_licensed"])
    elif code == "unmapped_property":
        c["properties"].append(rng.choice(["safety", "helpfulness"]))
        c["declared"] = "not_licensed"
    elif code == "missing_declared_property":
        c["use_kind"] = rng.choice([u for u in sorted(USE_NEEDS) if not set(USE_NEEDS[u]) <= set(c["properties"])])
    elif code == "missing_required_link":
        c["properties"].append(rng.choice([p for p in sorted(MAPPED) if p not in c["properties"]]))
        c["declared"] = "not_licensed"
    elif code == "not_fully_licensed":
        by_id[rng.choice(c["requires"])]["status"] = "unsupported"
        c["declared"] = "not_licensed"
    return doc


def build(seed=SEED, size=SIZE):
    rng = random.Random(seed)
    plan = [("sole", code) for code in TARGET_CODES for _ in range(30)]
    plan += [("clean", None)] * 140
    plan += [("random", None)] * (size - len(plan))
    rng.shuffle(plan)
    out = []
    for kind, code in plan:
        if kind == "random":
            out.append(random_statement(rng))
        elif kind == "clean":
            out.append(clean_statement(rng))
        else:
            out.append(perturb(clean_statement(rng), code, rng))
    return out


def parse_output(exit_code, stdout):
    lines = stdout.splitlines()
    verdict = lines[0].split(" ", 1)[0]
    labels, findings = {}, set()
    for line in lines[1:]:
        parts = line.split(" ")
        if parts[0] in ("ESCALATE", "HOLD"):
            findings.add((parts[1], parts[2]))
        else:
            labels[parts[0]] = parts[1].split("=", 1)[1]
    return {"verdict": verdict, "labels": labels, "findings": findings, "exit": exit_code}


def compare(statements, check_bytes, judge):
    """Run every statement through the CLI path and the oracle; count disagreements and sole findings."""
    disagreements = 0
    sole = Counter()
    verdicts = Counter()
    denies = 0
    for doc in statements:
        exit_code, out, err = check_bytes(json.dumps(doc).encode("utf-8"))
        if exit_code == 2:
            denies += 1
            disagreements += 1
            continue
        got = parse_output(exit_code, out)
        want = judge(doc)
        if (got["verdict"], got["labels"], got["findings"], got["exit"]) != (
                want["verdict"], want["labels"], want["findings"], want["exit"]):
            disagreements += 1
        verdicts[got["verdict"]] += 1
        if len(got["findings"]) == 1:
            sole[next(iter(got["findings"]))[0]] += 1
    return {"n": len(statements), "disagreements": disagreements, "denies": denies,
            "sole": sole, "verdicts": verdicts}
