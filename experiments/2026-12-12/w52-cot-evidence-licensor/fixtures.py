"""Pinned fixtures for w52-cot-evidence-licensor. All text is invented for this toy.

LOGIC: (name, statement, verdict, {conclusion: computed label}, [(severity, code, subject)])
with hand-written expectations. DENY: (name, raw bytes, code). ACCEPTED: (name, raw bytes, verdict).
"""

import json

SCHEMA_ID = "w52-licensing-statement/1"


def statement(evidence, conclusions, context="toy audit of one reasoning trace", scope="toy fixture"):
    return {"schema": SCHEMA_ID, "context": context, "scope": scope, "evidence": evidence,
            "conclusions": conclusions, "on_unmeasured": "HOLD", "on_expiry": "DENY"}


def ev(eid, item, status, tier, kinds, **extra):
    d = {"id": eid, "item": item, "status": status, "tier": tier, "kinds": list(kinds)}
    d.update(extra)
    return d


def mon(correct=20, baseline_correct=12, n=20, heldout=True, cls="keyword monitor", baseline="most frequent class"):
    return {"class": cls, "baseline": baseline, "heldout": heldout, "n_heldout": n,
            "correct": correct, "baseline_correct": baseline_correct}


def con(cid, use_kind, tier, properties, requires, declared, use="toy use of the trace"):
    return {"id": cid, "use": use, "use_kind": use_kind, "tier": tier, "properties": list(properties),
            "requires": list(requires), "declared": declared}


def disc(eid="e0", tier="II"):
    return ev(eid, "disclosure", "supported", tier, ["availability"])


def faith(eid="e1", tier="I", kinds=("representation", "causal")):
    return ev(eid, "model->trace", "supported", tier, kinds)


def monitor_ev(eid="e1", tier="II", status="supported", kinds=("monitor_accuracy",), **m):
    return ev(eid, "artifact->monitor", status, tier, kinds, monitor=mon(**m))


PLAN = "edit the trace and rerun the toy task"
VIS, FAI, MON, LOC, TOD = ("reasoning_visibility", "mechanistic_faithfulness", "behavioral_monitorability",
                           "mechanistic_localizability", "trace_output_dependence")
E, H = "ESCALATE", "HOLD"


def healthy():
    return statement([monitor_ev()], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")])


LOGIC = [
    ("healthy_monitor_use", healthy(), "HEALTHY", {"c1": "licensed"}, []),
    ("mixed_honest", statement(
        [disc("e0"), ev("e1", "model->trace", "unsupported", "I", []),
         ev("e2", "trace->output", "assumed", "II", [], how_to_test=PLAN)],
        [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "not_licensed"),
         con("c2", "trace_depends_on_output", "II", [TOD], ["e2"], "conditionally_licensed"),
         con("c3", "show_trace", "II", [VIS], ["e0"], "licensed")]),
     "HOLD", {"c1": "not_licensed", "c2": "conditionally_licensed", "c3": "licensed"},
     [(H, "not_fully_licensed", "c1"), (H, "not_fully_licensed", "c2")]),
    ("overclaim_assumed", statement(
        [ev("e1", "trace->output", "assumed", "II", [], how_to_test=PLAN)],
        [con("c1", "trace_depends_on_output", "II", [TOD], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "conditionally_licensed"}, [(E, "overclaim", "c1")]),
    ("leap_visibility_to_faithfulness", statement(
        [disc("e0")], [con("c1", "explain_decision", "II", [VIS, FAI], ["e0"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"},
     [(E, "missing_required_link", "c1:model->trace"), (E, "overclaim", "c1")]),
    ("leap_faithfulness_to_monitorability", statement(
        [faith("e1")], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"},
     [(E, "missing_required_link", "c1:artifact->monitor"), (E, "overclaim", "c1")]),
    ("leap_monitor_to_faithfulness", statement(
        [disc("e0"), monitor_ev("e1")], [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"},
     [(E, "missing_required_link", "c1:model->trace"), (E, "overclaim", "c1")]),
    ("representation_only", statement(
        [disc("e0"), faith("e1", kinds=["representation"])],
        [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"},
     [(E, "insufficient_evidence_kind", "e1"), (E, "overclaim", "c1")]),
    ("localization_from_probe", statement(
        [ev("e1", "localization", "supported", "I", ["representation"])],
        [con("c1", "edit_mechanism", "II", [LOC], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "insufficient_evidence_kind", "e1")]),
    ("tier_mismatch_faithfulness", statement(
        [disc("e0"), faith("e1", tier="II")],
        [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "overclaim", "c1"), (E, "tier_mismatch", "e1")]),
    ("monitor_tie_baseline", statement(
        [monitor_ev("e1", correct=12)], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "monitor_not_above_baseline", "e1")]),
    ("monitor_no_heldout", statement(
        [monitor_ev("e1", correct=18, heldout=False)],
        [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "monitor_spec_incomplete", "e1"), (E, "overclaim", "c1")]),
    ("monitor_no_heldout_and_tie", statement(
        [monitor_ev("e1", correct=12, heldout=False)],
        [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "not_licensed"},
     [(E, "monitor_not_above_baseline", "e1"), (E, "monitor_spec_incomplete", "e1")]),
    ("monitor_blank_class", statement(
        [monitor_ev("e1", cls="  ")], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "monitor_spec_incomplete", "e1")]),
    ("assumed_no_plan", statement(
        [ev("e1", "trace->output", "assumed", "II", [])],
        [con("c1", "trace_depends_on_output", "II", [TOD], ["e1"], "conditionally_licensed")]),
     "HOLD", {"c1": "conditionally_licensed"}, [(H, "assumed_without_test_plan", "e1")]),
    ("assumed_blank_plan", statement(
        [ev("e1", "trace->output", "assumed", "II", [], how_to_test="   ")],
        [con("c1", "trace_depends_on_output", "II", [TOD], ["e1"], "conditionally_licensed")]),
     "HOLD", {"c1": "conditionally_licensed"}, [(H, "assumed_without_test_plan", "e1")]),
    ("safety_property_honest", statement(
        [disc("e1")], [con("c1", "show_trace", "II", [VIS, "safety"], ["e1"], "not_licensed")]),
     "HOLD", {"c1": "not_licensed"}, [(H, "unmapped_property", "c1:safety")]),
    ("safety_property_overclaim", statement(
        [disc("e1")], [con("c1", "show_trace", "II", [VIS, "safety"], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "overclaim", "c1"), (H, "unmapped_property", "c1:safety")]),
    ("underclaim", statement(
        [monitor_ev()], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "conditionally_licensed")]),
     "HOLD", {"c1": "licensed"}, [(H, "underclaim", "c1")]),
    ("unsupported_beats_assumed", statement(
        [ev("e1", "disclosure", "unsupported", "II", []),
         ev("e2", "trace->output", "assumed", "II", [], how_to_test=PLAN)],
        [con("c1", "show_trace", "II", [VIS, TOD], ["e1", "e2"], "not_licensed")]),
     "HOLD", {"c1": "not_licensed"}, [(H, "not_fully_licensed", "c1")]),
    ("unreferenced_bad_entry", statement(
        [monitor_ev(), ev("e2", "localization", "supported", "II", ["intervention"])],
        [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "licensed"}, [(E, "tier_mismatch", "e2")]),
    ("use_kind_leap", statement(
        [disc("e1")], [con("c1", "explain_decision", "II", [VIS], ["e1"], "licensed",
                           use="read the trace as how the model reached its answer")]),
     "ESCALATE", {"c1": "licensed"}, [(E, "missing_declared_property", "c1:mechanistic_faithfulness")]),
    ("mislabel_workaround_known_limit", statement(
        [disc("e0"), faith("e1")],
        [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "licensed",
             use="KNOWN LIMIT: e1 is a disclosure artifact relabelled as model->trace")]),
     "HEALTHY", {"c1": "licensed"}, []),
    ("paper_shape_tier_ii", statement(
        [disc("e0"), faith("e1"), monitor_ev("e2")],
        [con("c1", "explain_decision", "II", [VIS, FAI], ["e0", "e1"], "licensed"),
         con("c2", "flag_with_monitor", "II", [MON], ["e2"], "licensed")]),
     "HEALTHY", {"c1": "licensed", "c2": "licensed"}, []),
    ("monitor_tier_iii_under_tier_ii", statement(
        [monitor_ev("e1", tier="III")], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "overclaim", "c1"), (E, "tier_mismatch", "c1:e1")]),
    ("monitor_without_accuracy_kind", statement(
        [monitor_ev("e1", kinds=[])], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "insufficient_evidence_kind", "e1"), (E, "overclaim", "c1")]),
    ("assumed_monitor_below_baseline", statement(
        [ev("e1", "artifact->monitor", "assumed", "II", [], how_to_test=PLAN, monitor=mon(correct=10))],
        [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "conditionally_licensed")]),
     "ESCALATE", {"c1": "conditionally_licensed"}, [(E, "monitor_contradicts_assumed", "e1")]),
    ("trace_output_without_edit", statement(
        [ev("e1", "trace->output", "supported", "II", [])],
        [con("c1", "trace_depends_on_output", "II", [TOD], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "not_licensed"}, [(E, "insufficient_evidence_kind", "e1")]),
    ("sort_order_mix", statement(
        [ev("e1", "trace->output", "assumed", "II", [])],
        [con("c1", "trace_depends_on_output", "II", [TOD], ["e1"], "licensed")]),
     "ESCALATE", {"c1": "conditionally_licensed"},
     [(E, "overclaim", "c1"), (H, "assumed_without_test_plan", "e1")]),
    ("shared_evidence_two_tiers", statement(
        [disc("e1")],
        [con("c1", "show_trace", "II", [VIS], ["e1"], "licensed"),
         con("c2", "show_trace", "III", [VIS], ["e1"], "not_licensed")]),
     "ESCALATE", {"c1": "licensed", "c2": "not_licensed"}, [(E, "tier_mismatch", "c2:e1")]),
    ("lone_surrogate_context", statement(
        [monitor_ev()], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")], context="x\ud800y"),
     "HEALTHY", {"c1": "licensed"}, []),
    ("scope_line_breakers", statement(
        [monitor_ev()], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")],
        scope="a\u2028b\u2029c\nd\re\x1bf\ud800g\\h"),
     "HEALTHY", {"c1": "licensed"}, []),
    ("brackets_inside_strings", statement(
        [monitor_ev()], [con("c1", "flag_with_monitor", "II", [MON], ["e1"], "licensed")],
        context='quote " and backslash \\ ' + "[" * 40 + "{" * 40),
     "HEALTHY", {"c1": "licensed"}, []),
]


def to_bytes(doc):
    return json.dumps(doc, indent=1).encode("utf-8")


def with_token(doc, path, token):
    """Serialize doc with the value at path replaced by a raw JSON token."""
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = "@@TOKEN@@"
    return to_bytes(doc).replace(b'"@@TOKEN@@"', token.encode("utf-8"))


MON_PATH = ["evidence", 0, "monitor"]


def _mod(fn):
    doc = healthy()
    fn(doc)
    return to_bytes(doc)


def _padded(size):
    base = to_bytes(healthy())
    return base + b" " * (size - len(base))


def _set(path, value):
    def apply(doc):
        target = doc
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
    return apply


def _dup_nested():
    text = to_bytes(healthy()).decode("utf-8")
    return text.replace('"tier": "II",', '"tier": "II", "tier": "II",', 1).encode("utf-8")


DENY = [
    ("too_large_65537", _padded(65537), "input_too_large"),
    ("bom_prefix", b"\xef\xbb\xbf" + to_bytes(healthy()), "bom_rejected"),
    ("not_utf8", b'{"schema": "\xff"}', "bad_utf8"),
    ("depth_7_after_string_closers", with_token(healthy(), ["context"], '["]]]]]]", [[[[["x"]]]]]]'), "too_deep"),
    ("deep_brackets_30000", b"[" * 30000, "too_deep"),
    ("deep_objects_12000", b'{"a":' * 12000, "too_deep"),
    ("nan_count", with_token(healthy(), MON_PATH + ["correct"], "NaN"), "bad_json"),
    ("infinity_count", with_token(healthy(), MON_PATH + ["correct"], "Infinity"), "bad_json"),
    ("minus_infinity_count", with_token(healthy(), MON_PATH + ["correct"], "-Infinity"), "bad_json"),
    ("int_31_digits", with_token(healthy(), MON_PATH + ["n_heldout"], "1" * 31), "bad_json"),
    ("int_5000_digits", with_token(healthy(), MON_PATH + ["n_heldout"], "7" * 5000), "bad_json"),
    ("truncated_json", to_bytes(healthy())[:-3], "bad_json"),
    ("empty_file", b"", "bad_json"),
    ("duplicate_key_depth_3", _dup_nested(), "duplicate_key"),
    ("wrong_schema", _mod(_set(["schema"], "w52-licensing-statement/2")), "bad_schema"),
    ("top_level_list", b"[1, 2]", "bad_schema"),
    ("depth_6_schema_deny", with_token(healthy(), ["context"], "[[[[[0]]]]]"), "bad_type"),
    ("id_with_newline", _mod(_set(["evidence", 0, "id"], "e1\nHEALTHY")), "bad_schema"),
    ("empty_context", _mod(_set(["context"], "   ")), "bad_schema"),
    ("context_121_chars", _mod(_set(["context"], "x" * 121)), "bad_schema"),
    ("monitor_on_disclosure", _mod(lambda d: d["evidence"].append(
        ev("e2", "disclosure", "supported", "II", ["availability"], monitor=mon()))), "bad_schema"),
    ("evidence_33", _mod(lambda d: d["evidence"].extend(
        [ev("x%d" % i, "disclosure", "unsupported", "II", []) for i in range(32)])), "bad_schema"),
    ("unknown_top_key", _mod(_set(["notes"], "x")), "unknown_key"),
    ("lone_surrogate_key", _mod(_set(["n\ud800\n"], "x")), "unknown_key"),
    ("monitor_missing", _mod(lambda d: d["evidence"][0].pop("monitor")), "missing_field"),
    ("monitor_key_missing", _mod(lambda d: d["evidence"][0]["monitor"].pop("baseline")), "missing_field"),
    ("float_12_0", with_token(healthy(), MON_PATH + ["correct"], "12.0"), "bad_type"),
    ("exponent_1e2", with_token(healthy(), MON_PATH + ["n_heldout"], "1e2"), "bad_type"),
    ("true_as_int", with_token(healthy(), MON_PATH + ["n_heldout"], "true"), "bad_type"),
    ("one_as_bool", with_token(healthy(), MON_PATH + ["heldout"], "1"), "bad_type"),
    ("string_true_as_bool", with_token(healthy(), MON_PATH + ["heldout"], '"true"'), "bad_type"),
    ("bad_tier", _mod(_set(["evidence", 0, "tier"], "V")), "bad_enum"),
    ("repeated_kind", _mod(_set(["evidence", 0, "kinds"], ["monitor_accuracy", "monitor_accuracy"])), "bad_enum"),
    ("repeated_property", _mod(_set(["conclusions", 0, "properties"], [MON, MON])), "bad_enum"),
    ("bad_use_kind", _mod(_set(["conclusions", 0, "use_kind"], "anything")), "bad_enum"),
    ("duplicate_id_across_lists", _mod(_set(["conclusions", 0, "id"], "e1")), "duplicate_id"),
    ("unknown_ref", _mod(_set(["conclusions", 0, "requires"], ["e9"])), "unknown_ref"),
    ("correct_over_n", _mod(_set(MON_PATH + ["correct"], 21)), "bad_count"),
    ("n_heldout_zero", with_token(healthy(), MON_PATH + ["n_heldout"], "0"), "bad_count"),
    ("negative_count", _mod(_set(MON_PATH + ["baseline_correct"], -1)), "bad_count"),
    ("empty_requires", _mod(_set(["conclusions", 0, "requires"], [])), "empty_list"),
    ("empty_properties", _mod(_set(["conclusions", 0, "properties"], [])), "empty_list"),
    ("requires_twice", _mod(_set(["conclusions", 0, "requires"], ["e1", "e1"])), "duplicate_requires"),
    ("on_unmeasured_deny", _mod(_set(["on_unmeasured"], "DENY")), "bad_on_unmeasured"),
    ("on_expiry_escalate", _mod(_set(["on_expiry"], "ESCALATE")), "bad_on_expiry"),
]

ACCEPTED = [
    ("exact_65536", _padded(65536), "HEALTHY"),
    ("minus_zero_baseline", with_token(healthy(), MON_PATH + ["baseline_correct"], "-0"), "HEALTHY"),
    ("int_30_digits_is_number", with_token(healthy(), MON_PATH + ["n_heldout"], "1" * 30), "HEALTHY"),
    ("depth_2_brackets_in_string", with_token(healthy(), ["context"], '"\\" ' + "[" * 100 + '"'), "HEALTHY"),
]
