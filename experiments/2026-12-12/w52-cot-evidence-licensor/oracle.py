"""Independent oracle for w52-cot-evidence-licensor.

It shares no code with licensor.py. It works from a flat fact table (one row per
evidence entry) and an order-based minimum (unsupported 0 < assumed 1 <
supported 2). It takes statements that already passed schema checks.
"""

ORDER = {"unsupported": 0, "assumed": 1, "supported": 2}
LABEL_OF = ["not_licensed", "conditionally_licensed", "licensed"]
LABEL_RANK = {"not_licensed": 0, "conditionally_licensed": 1, "licensed": 2}

# item -> (tier rule, kinds needed). Rules: "one" = tier I only; "match" = tiers
# II-IV and equal to the conclusion's tier; "free" = no tier rule.
ITEM_RULES = {
    "disclosure": ("match", frozenset(["availability"])),
    "model->trace": ("one", frozenset(["representation", "causal"])),
    "trace->output": ("free", frozenset(["trace_edit"])),
    "artifact->monitor": ("match", frozenset(["monitor_accuracy"])),
    "localization": ("one", frozenset(["intervention"])),
}
PROP_TO_ITEM = [
    ("reasoning_visibility", "disclosure"),
    ("mechanistic_faithfulness", "model->trace"),
    ("behavioral_monitorability", "artifact->monitor"),
    ("mechanistic_localizability", "localization"),
    ("trace_output_dependence", "trace->output"),
]
USE_NEEDS = {
    "show_trace": ["reasoning_visibility"],
    "explain_decision": ["reasoning_visibility", "mechanistic_faithfulness"],
    "flag_with_monitor": ["behavioral_monitorability"],
    "edit_mechanism": ["mechanistic_localizability"],
    "trace_depends_on_output": ["trace_output_dependence"],
}
ESCALATE_CODES = frozenset([
    "missing_declared_property", "missing_required_link", "overclaim", "tier_mismatch",
    "insufficient_evidence_kind", "monitor_spec_incomplete", "monitor_not_above_baseline",
    "monitor_contradicts_assumed",
])
HOLD_CODES = frozenset(["not_fully_licensed", "assumed_without_test_plan", "unmapped_property", "underclaim"])


def label_min(statuses):
    return LABEL_OF[min(ORDER[s] for s in statuses)]


def fact_table(statement):
    table = {}
    for e in statement["evidence"]:
        rule, need = ITEM_RULES[e["item"]]
        mon = e.get("monitor")
        problems = set()
        if e["status"] == "supported":
            if (rule == "one" and e["tier"] != "I") or (rule == "match" and e["tier"] not in ("II", "III", "IV")):
                problems.add("tier_mismatch")
            if need - set(e["kinds"]):
                problems.add("insufficient_evidence_kind")
            if mon is not None:
                if mon["heldout"] is False or mon["class"].strip() == "" or mon["baseline"].strip() == "":
                    problems.add("monitor_spec_incomplete")
                if mon["correct"] - mon["baseline_correct"] < 1:
                    problems.add("monitor_not_above_baseline")
        if e["status"] == "assumed":
            if len(e.get("how_to_test", "").strip()) == 0:
                problems.add("assumed_without_test_plan")
            if mon is not None and (mon["heldout"] is False or mon["correct"] - mon["baseline_correct"] < 1):
                problems.add("monitor_contradicts_assumed")
        table[e["id"]] = {"item": e["item"], "status": e["status"], "tier": e["tier"],
                          "rule": rule, "problems": frozenset(problems)}
    return table


def judge(statement):
    table = fact_table(statement)
    found = set((p, eid) for eid, row in table.items() for p in row["problems"])
    mapped = dict(PROP_TO_ITEM)
    labels = {}
    for c in statement["conclusions"]:
        cid = c["id"]
        statuses = []
        items_seen = set()
        for rid in c["requires"]:
            row = table[rid]
            items_seen.add(row["item"])
            off_tier = row["status"] == "supported" and row["rule"] == "match" and row["tier"] != c["tier"]
            if off_tier:
                found.add(("tier_mismatch", "%s:%s" % (cid, rid)))
            st = row["status"]
            if st == "supported" and (row["problems"] or off_tier):
                st = "unsupported"
            statuses.append(st)
        for p in c["properties"]:
            if p not in mapped:
                found.add(("unmapped_property", "%s:%s" % (cid, p)))
            elif mapped[p] not in items_seen:
                found.add(("missing_required_link", "%s:%s" % (cid, mapped[p])))
                statuses.append("unsupported")
        for p in USE_NEEDS[c["use_kind"]]:
            if p not in c["properties"]:
                found.add(("missing_declared_property", "%s:%s" % (cid, p)))
        lab = "not_licensed" if [p for p in c["properties"] if p not in mapped] else label_min(statuses)
        gap = LABEL_RANK[c["declared"]] - LABEL_RANK[lab]
        if gap > 0:
            found.add(("overclaim", cid))
        if gap < 0:
            found.add(("underclaim", cid))
        labels[cid] = lab
    touched = set(s.split(":")[0] for _, s in found)
    for c in statement["conclusions"]:
        lab = labels[c["id"]]
        if c["declared"] == lab and lab != "licensed":
            if c["id"] not in touched and not touched.intersection(c["requires"]):
                found.add(("not_fully_licensed", c["id"]))
    codes = set(code for code, _ in found)
    if codes & ESCALATE_CODES:
        verdict = "ESCALATE"
    elif codes & HOLD_CODES:
        verdict = "HOLD"
    else:
        verdict = "HEALTHY"
    return {"verdict": verdict, "labels": labels, "findings": found, "exit": 0 if verdict == "HEALTHY" else 1}
