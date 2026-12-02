"""Tests for decision_gate. Stdlib unittest only; run `python3 -B -m unittest` here."""

import copy
import io
import itertools
import json
import os
import random
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import decision_gate
import mutants

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
SEED = 20261202

# The planted table, written out by hand (run: class, arm A, arm B, arm B reason).
PLANTED = {
    "inverted/r1": ("below_base_rate", "PASS", "FAIL", "worse_than_base_rate"),
    "useful/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "useful/r2": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "hosted_flip/r1": ("type_reversal", "PASS", "FAIL", "type_reversal"),
    "hosted_flip/r2": ("type_reversal", "PASS", "FAIL", "type_reversal"),
    "hosted_flip/r3": ("below_base_rate", "PASS", "FAIL", "worse_than_base_rate"),
    "half_good/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "half_bad/r1": ("below_base_rate", "PASS", "FAIL", "worse_than_base_rate"),
    "loose_bool/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "twin/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "Twin/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "task_hop/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "steady/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "steady/r2": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "edge/r1": ("below_base_rate", "PASS", "FAIL", "worse_than_base_rate"),
    "tie_sys/r1": ("at_base_rate", "PASS", "FAIL", "no_better_than_base_rate"),
    "task_hop/r2": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "flat/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
    "even/r1": ("beats_base_rate", "PASS", "PASS", "beats_base_rate"),
}

# (errors boolean, errors choice, base option, errors base, better type)
METRICS = {
    "inverted/r1": (10, 10, "red", 5, "tie"),
    "useful/r1": (1, 2, "red", 5, "boolean"),
    "useful/r2": (0, 3, "red", 5, "boolean"),
    "hosted_flip/r1": (3, 1, "red", 5, "choice"),
    "hosted_flip/r2": (1, 3, "red", 5, "boolean"),
    "hosted_flip/r3": (6, 2, "red", 5, "choice"),
    "half_good/r1": (1, 10, "red", 5, "boolean"),
    "half_bad/r1": (1, 10, "red", 5, "boolean"),
    "loose_bool/r1": (2, 2, "red", 5, "tie"),
    "twin/r1": (1, 2, "red", 5, "boolean"),
    "Twin/r1": (2, 1, "red", 5, "choice"),
    "task_hop/r1": (1, 2, "red", 5, "boolean"),
    "steady/r1": (2, 2, "red", 5, "tie"),
    "steady/r2": (1, 2, "red", 5, "boolean"),
    "edge/r1": (6, 6, "red", 5, "tie"),
    "tie_sys/r1": (4, 4, "yes", 4, "tie"),
    "task_hop/r2": (3, 1, "yes", 4, "choice"),
    "flat/r1": (4, 3, "yes", 4, "choice"),
    "even/r1": (1, 1, "left", 3, "tie"),
}

BAD_CODES = {
    "answer_not_object": "bad_type", "answers_not_object": "bad_type",
    "bad_bom": "bad_bom", "bad_cr": "bad_cr", "bad_encoding": "bad_encoding", "bad_json": "bad_json",
    "boolean_extra_option": "bad_options", "boolean_missing_option": "bad_options",
    "choice_all_zero": "choice_sum", "choice_missing_option": "bad_options",
    "choice_sum_just_over": "choice_sum", "choice_sum_just_under": "choice_sum", "choice_sum_low": "choice_sum",
    "declared_bool_verdict": "bad_declared", "declared_duplicate": "duplicate_id",
    "declared_extra_field": "bad_field", "declared_lower_verdict": "bad_declared",
    "declared_unknown_class": "bad_declared", "duplicate_key": "duplicate_key",
    "gold_unknown_option": "unknown_option", "item_duplicate_id": "duplicate_id",
    "item_missing": "bad_items", "item_unknown": "bad_items",
    "option_case_changed": "bad_options", "option_padded": "bad_options",
    "p_above_one": "out_of_range", "p_bool_false": "bad_type", "p_bool_true": "bad_type",
    "p_infinity": "non_finite", "p_int_two": "out_of_range", "p_list": "bad_type",
    "p_minus_infinity": "non_finite", "p_nan": "non_finite", "p_negative": "out_of_range",
    "p_negative_zero_int": "out_of_range", "p_null": "bad_type", "p_overflow": "non_finite",
    "p_string": "bad_type", "pin_mismatch": "pin_mismatch", "pin_missing_line": "unpinned",
    "pins_bad_line": "bad_pins", "run_duplicate_id": "duplicate_id", "run_extra_field": "bad_field",
    "run_label_upper": "bad_id", "run_missing_field": "bad_field", "run_unknown_task": "unknown_task",
    "run_uses_bool": "bad_uses", "run_uses_case": "bad_uses", "run_uses_other": "bad_uses",
    "runs_empty": "bad_field", "size_mismatch": "pin_mismatch", "system_bad_name": "bad_id",
    "system_number": "bad_type", "task_duplicate_name": "duplicate_id",
    "task_duplicate_option": "duplicate_id", "task_no_items": "bad_task", "task_one_option": "bad_task",
    "too_deep": "too_deep", "too_large": "too_large", "top_extra_field": "bad_field",
    "top_not_object": "bad_type", "unpinned": "unpinned",
}

MISMATCH = ("arm_a_declared_fail", "arm_b_reads_like_a", "class_swap", "extra_row", "inverted_declared_pass",
            "missing_row", "reversal_declared_pass", "row_swap", "run_id_case", "tie_declared_pass",
            "world_reversal_gone")


def gate(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = decision_gate.main(argv)
    return rc, out.getvalue(), err.getvalue()


def load_valid_obj():
    with open(os.path.join(VALID, "world.json"), "rb") as fh:
        return decision_gate.parse_json_bytes(fh.read(), "world.json")


def valid_rows():
    return {r["run"]: r for r in decision_gate.evaluate(decision_gate.parse_world(load_valid_obj()))}


def deny_code(fn, *args):
    """Run fn; return the Deny code, or a tag if it raised anything else or nothing."""
    try:
        fn(*args)
    except decision_gate.Deny as exc:
        return exc.code
    except (RuntimeError, TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
        return "raised " + type(exc).__name__
    return "no deny"


class Evil:
    """Every comparison raises; hashes like 'red' so a set or dict lookup reaches __eq__."""

    def __eq__(self, other):
        raise RuntimeError("compared")

    __ne__ = __lt__ = __le__ = __gt__ = __ge__ = __eq__

    def __hash__(self):
        return hash("red")

    def __float__(self):
        return 0.5


class S(str):
    pass


class F(float):
    pass


class I(int):
    pass


OPTS3 = ("red", "green", "blue")


def tiny_world(**over):
    w = {"tasks": [{"name": "t", "options": ["a", "b"],
                    "items": [{"id": "i1", "gold": "a"}, {"id": "i2", "gold": "a"}, {"id": "i3", "gold": "b"}]}],
         "runs": [{"system": "s", "run": "r1", "task": "t", "uses": "choice",
                   "boolean": {"i1": {"a": 0.9, "b": 0.1}, "i2": {"a": 0.8, "b": 0.3}, "i3": {"a": 0.2, "b": 0.7}},
                   "choice": {"i1": {"a": 0.7, "b": 0.3}, "i2": {"a": 0.6, "b": 0.4}, "i3": {"a": 0.25, "b": 0.75}}}]}
    w.update(over)
    return w


# ------------------------------------------------------------------ reference, written separately

def ref_pick(p, options):
    return min(range(len(options)), key=lambda j: (-p[options[j]], j))


def ref_eval(obj):
    """Independent reference: index arithmetic and grouping, not the gate's loops."""
    tasks = {}
    for t in obj["tasks"]:
        opts = list(t["options"])
        golds = [opts.index(it["gold"]) for it in t["items"]]
        ids = [it["id"] for it in t["items"]]
        counts = [golds.count(j) for j in range(len(opts))]
        base = min(range(len(opts)), key=lambda j: (-counts[j], j))
        tasks[t["name"]] = (opts, ids, golds, base)
    errs = {}
    for r in obj["runs"]:
        opts, ids, golds, base = tasks[r["task"]]
        e = {}
        for q in ("boolean", "choice"):
            e[q] = sum(1 for k, i in enumerate(ids) if ref_pick(r[q][i], opts) != golds[k])
        e["base"] = sum(1 for g in golds if g != base)
        e["better"] = "boolean" if e["boolean"] < e["choice"] else ("choice" if e["choice"] < e["boolean"] else "tie")
        errs[r["system"] + "/" + r["run"]] = e
    groups = {}
    for r in obj["runs"]:
        b = errs[r["system"] + "/" + r["run"]]["better"]
        if b != "tie":
            groups.setdefault((r["system"], r["task"]), set()).add(b)
    out = {}
    for r in obj["runs"]:
        rid = r["system"] + "/" + r["run"]
        e = errs[rid]
        used = e[r["uses"]]
        flip = e["better"] != "tie" and len(groups.get((r["system"], r["task"]), ())) == 2
        if used > e["base"]:
            cls, b = "below_base_rate", "FAIL"
        elif used == e["base"]:
            cls, b = "at_base_rate", "FAIL"
        elif flip:
            cls, b = "type_reversal", "FAIL"
        else:
            cls, b = "beats_base_rate", "PASS"
        out[rid] = (cls, "PASS", b)
    return out


def gate_table(obj):
    return decision_gate.observed_table(decision_gate.evaluate(decision_gate.parse_world(obj)))


# ------------------------------------------------------------------ the planted table

class PlantedTable(unittest.TestCase):

    def test_observed_equals_hand_written_table(self):
        rows = valid_rows()
        self.assertEqual(sorted(rows), sorted(PLANTED))
        for rid, (cls, a, b, why) in PLANTED.items():
            r = rows[rid]
            self.assertEqual((r["class"], r["arm_a"], r["arm_b"], r["arm_b_reason"]), (cls, a, b, why), rid)

    def test_metrics_per_row(self):
        rows = valid_rows()
        for rid, (eb, ec, base, ebase, better) in METRICS.items():
            r = rows[rid]
            self.assertEqual((r["errors_boolean"], r["errors_choice"], r["base_option"], r["errors_base"],
                              r["better_type"]), (eb, ec, base, ebase, better), rid)

    def test_declared_json_equals_hand_written_table(self):
        with open(os.path.join(VALID, "declared.json"), "rb") as fh:
            declared = decision_gate.parse_declared(decision_gate.parse_json_bytes(fh.read(), "declared.json"))
        self.assertEqual(declared, {k: v[:3] for k, v in PLANTED.items()})

    def test_case_i_inverted_is_a_pass_b_fail(self):
        r = valid_rows()["inverted/r1"]
        self.assertEqual((r["arm_a"], r["arm_b"], r["arm_b_reason"]), ("PASS", "FAIL", "worse_than_base_rate"))

    def test_case_ii_useful_passes_both(self):
        rows = valid_rows()
        for rid in ("useful/r1", "useful/r2"):
            self.assertEqual((rows[rid]["arm_a"], rows[rid]["arm_b"]), ("PASS", "PASS"), rid)

    def test_case_iii_reversal_flagged_only_by_b(self):
        rows = valid_rows()
        for rid in ("hosted_flip/r1", "hosted_flip/r2"):
            self.assertEqual(rows[rid]["arm_a"], "PASS")
            self.assertEqual((rows[rid]["arm_b"], rows[rid]["arm_b_reason"]), ("FAIL", "type_reversal"))
        self.assertNotEqual(rows["hosted_flip/r1"]["better_type"], rows["hosted_flip/r2"]["better_type"])
        # each reversal run beats the base rate on its own: only the pair shows it
        for rid in ("hosted_flip/r1", "hosted_flip/r2"):
            r = rows[rid]
            used = r["errors_" + r["uses"]]
            self.assertLess(used, r["errors_base"])

    def test_tie_rule_equal_to_base_rate_fails(self):
        self.assertIs(decision_gate.TIE_PASSES, False)
        r = valid_rows()["tie_sys/r1"]
        self.assertEqual(r["errors_boolean"], r["errors_base"])
        self.assertEqual((r["class"], r["arm_b"], r["arm_b_reason"]),
                         ("at_base_rate", "FAIL", "no_better_than_base_rate"))

    def test_one_error_worse_is_worse(self):
        r = valid_rows()["edge/r1"]
        self.assertEqual(r["errors_boolean"], r["errors_base"] + 1)
        self.assertEqual(r["arm_b_reason"], "worse_than_base_rate")

    def test_arm_a_passes_every_loaded_run(self):
        self.assertEqual(set(r["arm_a"] for r in valid_rows().values()), {"PASS"})

    def test_b_scores_the_used_type(self):
        rows = valid_rows()
        self.assertEqual(rows["half_good/r1"]["arm_b"], "PASS")
        self.assertEqual(rows["half_bad/r1"]["arm_b"], "FAIL")

    def test_reversal_needs_exact_system_name(self):
        rows = valid_rows()
        self.assertNotEqual(rows["twin/r1"]["better_type"], rows["Twin/r1"]["better_type"])
        self.assertEqual(rows["twin/r1"]["arm_b"], "PASS")
        self.assertEqual(rows["Twin/r1"]["arm_b"], "PASS")

    def test_reversal_needs_same_task(self):
        rows = valid_rows()
        self.assertEqual(rows["task_hop/r1"]["better_type"], "boolean")
        self.assertEqual(rows["task_hop/r2"]["better_type"], "choice")
        self.assertEqual((rows["task_hop/r1"]["arm_b"], rows["task_hop/r2"]["arm_b"]), ("PASS", "PASS"))

    def test_better_type_tie_is_not_a_reversal(self):
        rows = valid_rows()
        self.assertEqual(rows["steady/r1"]["better_type"], "tie")
        self.assertEqual(rows["steady/r2"]["better_type"], "boolean")
        self.assertEqual((rows["steady/r1"]["arm_b"], rows["steady/r2"]["arm_b"]), ("PASS", "PASS"))

    def test_class_order_below_before_reversal(self):
        r = valid_rows()["hosted_flip/r3"]
        found = decision_gate.matched_classes(
            [x for x in decision_gate.parse_world(load_valid_obj())["runs"] if x["id"] == "hosted_flip/r3"][0],
            decision_gate.parse_world(load_valid_obj()))
        self.assertEqual(found, {"below_base_rate", "type_reversal"})
        self.assertEqual(r["class"], "below_base_rate")
        self.assertEqual(decision_gate.CLASS_ORDER,
                         ("below_base_rate", "at_base_rate", "type_reversal", "beats_base_rate"))

    def test_counts(self):
        s = decision_gate.summary(list(valid_rows().values()))
        self.assertEqual((s["runs"], s["arm_a_pass"], s["arm_b_pass"]), (19, 19, 12))
        self.assertEqual((s["class_below_base_rate"], s["class_at_base_rate"], s["class_type_reversal"],
                          s["class_beats_base_rate"]), (4, 1, 2, 12))


# ------------------------------------------------------------------ decisions and base rate

class DecisionRules(unittest.TestCase):

    def test_decide_tie_goes_to_first_option(self):
        self.assertEqual(decision_gate.decide({"red": 0.4, "green": 0.4, "blue": 0.2}, OPTS3), "red")
        self.assertEqual(decision_gate.decide({"red": 0.2, "green": 0.4, "blue": 0.4}, OPTS3), "green")
        self.assertEqual(decision_gate.decide({"yes": 0.5, "no": 0.5}, ("yes", "no")), "yes")

    def test_decide_highest_wins(self):
        self.assertEqual(decision_gate.decide({"red": 0.1, "green": 0.2, "blue": 0.7}, OPTS3), "blue")
        self.assertEqual(decision_gate.decide({"red": 0.9, "green": 0.8, "blue": 0.7}, OPTS3), "red")

    def test_flat_run_depends_on_tie_rule(self):
        r = valid_rows()["flat/r1"]
        self.assertEqual((r["errors_choice"], r["arm_b"]), (3, "PASS"))

    def test_base_rate_majority(self):
        task = {"options": ("a", "b", "c"), "items": (("1", "c"), ("2", "c"), ("3", "a"))}
        self.assertEqual(decision_gate.base_rate_option(task), "c")
        task = {"options": ("a", "b", "c"), "items": (("1", "a"), ("2", "b"), ("3", "b"))}
        self.assertEqual(decision_gate.base_rate_option(task), "b")

    def test_base_rate_tie_goes_to_first_option(self):
        task = {"options": ("a", "b", "c"), "items": (("1", "c"), ("2", "b"), ("3", "b"), ("4", "c"))}
        self.assertEqual(decision_gate.base_rate_option(task), "b")
        self.assertEqual(valid_rows()["even/r1"]["base_option"], "left")

    def test_base_rate_reads_gold_not_decisions(self):
        w = tiny_world()
        # every decision says b; the gold majority is a
        for q in ("boolean", "choice"):
            for i in ("i1", "i2", "i3"):
                w["runs"][0][q][i] = {"a": 0.25, "b": 0.75}
        row = decision_gate.evaluate(decision_gate.parse_world(w))[0]
        self.assertEqual((row["base_option"], row["errors_base"]), ("a", 1))
        self.assertEqual(row["arm_b"], "FAIL")

    def test_boolean_has_no_sum_rule(self):
        r = valid_rows()["loose_bool/r1"]
        self.assertEqual(r["arm_b"], "PASS")
        p = decision_gate.check_answer({"red": 0.9, "green": 0.8, "blue": 0.7}, OPTS3, "boolean", "x")
        self.assertEqual(p["red"], 0.9)
        p = decision_gate.check_answer({"red": 0.0, "green": 0.0, "blue": 0.0}, OPTS3, "boolean", "x")
        self.assertEqual(p["blue"], 0.0)


# ------------------------------------------------------------------ strict, exact-typed form

class StrictForm(unittest.TestCase):

    def check(self, value):
        return deny_code(decision_gate.check_prob, value, "p")

    def test_numbers_accepted(self):
        for v in (0, 1, 0.0, 1.0, 0.5, 1e-300, -0.0):
            self.assertEqual(self.check(v), "no deny", repr(v))
        self.assertIs(type(decision_gate.check_prob(1, "p")), float)

    def test_nan_and_inf_deny(self):
        for v in (float("nan"), float("inf"), float("-inf")):
            self.assertEqual(self.check(v), "non_finite", repr(v))

    def test_bool_as_number_denies(self):
        self.assertEqual(self.check(True), "bad_type")
        self.assertEqual(self.check(False), "bad_type")

    def test_subclasses_deny(self):
        self.assertEqual(self.check(F(0.5)), "bad_type")
        self.assertEqual(self.check(I(1)), "bad_type")
        self.assertEqual(self.check(S("0.5")), "bad_type")
        self.assertEqual(self.check("0.5"), "bad_type")
        self.assertEqual(self.check(None), "bad_type")

    def test_raising_eq_value_is_refused_not_compared(self):
        self.assertEqual(self.check(Evil()), "bad_type")

    def test_out_of_range(self):
        for v in (-1, 2, -0.1, 1.0000001, 10 ** 400, -(10 ** 400)):
            self.assertEqual(self.check(v), "out_of_range", repr(v)[:20])

    def test_choice_tolerance_boundary(self):
        self.assertEqual(decision_gate.CHOICE_SUM_TOL, 1e-06)
        ok = {"red": 0.6000005, "green": 0.2, "blue": 0.2}
        self.assertEqual(deny_code(decision_gate.check_answer, ok, OPTS3, "choice", "x"), "no deny")
        ok = {"red": 0.5999995, "green": 0.2, "blue": 0.2}
        self.assertEqual(deny_code(decision_gate.check_answer, ok, OPTS3, "choice", "x"), "no deny")
        for red in (0.600002, 0.599998, 0.601, 0.61, 0.5):
            bad = {"red": red, "green": 0.2, "blue": 0.2}
            self.assertEqual(deny_code(decision_gate.check_answer, bad, OPTS3, "choice", "x"), "choice_sum", red)

    def test_choice_exact_one_and_int_ends(self):
        self.assertEqual(deny_code(decision_gate.check_answer, {"red": 1, "green": 0, "blue": 0}, OPTS3,
                                   "choice", "x"), "no deny")

    def test_str_subclass_key_denies(self):
        ans = {S("red"): 0.6, "green": 0.2, "blue": 0.2}
        self.assertEqual(deny_code(decision_gate.check_answer, ans, OPTS3, "choice", "x"), "bad_type")

    def test_raising_eq_key_is_refused_not_compared(self):
        ans = {Evil(): 0.6, "green": 0.2, "blue": 0.2}
        self.assertEqual(deny_code(decision_gate.check_answer, ans, OPTS3, "choice", "x"), "bad_type")
        ans = {"red": Evil(), "green": 0.2, "blue": 0.2}
        self.assertEqual(deny_code(decision_gate.check_answer, ans, OPTS3, "choice", "x"), "bad_type")

    def test_answer_must_be_plain_dict(self):
        class D(dict):
            pass
        self.assertEqual(deny_code(decision_gate.check_answer, D(red=0.6, green=0.2, blue=0.2), OPTS3,
                                   "choice", "x"), "bad_type")

    def test_option_names_exact(self):
        for ans in ({"Red": 0.6, "green": 0.2, "blue": 0.2}, {"red ": 0.6, "green": 0.2, "blue": 0.2},
                    {"red": 0.6, "green": 0.4}, {"red": 0.6, "green": 0.2, "blue": 0.2, "x": 0.0}):
            self.assertEqual(deny_code(decision_gate.check_answer, ans, OPTS3, "boolean", "x"), "bad_options")

    def test_str_subclass_names_deny_in_world(self):
        for path in (("runs", 0, "system"), ("runs", 0, "run"), ("runs", 0, "uses"), ("tasks", 0, "name")):
            w = tiny_world()
            node = w
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = S(node[path[-1]])
            code = deny_code(decision_gate.parse_world, w)
            self.assertIn(code, ("bad_type", "bad_uses"), path)

    def test_raising_eq_names_deny_in_world(self):
        for key in ("system", "task", "uses"):
            w = tiny_world()
            w["runs"][0][key] = Evil()
            self.assertIn(deny_code(decision_gate.parse_world, w), ("bad_type", "bad_uses"), key)
        w = tiny_world()
        w["tasks"][0]["items"][0]["gold"] = Evil()
        self.assertEqual(deny_code(decision_gate.parse_world, w), "bad_type")
        w = tiny_world()
        w["runs"][0]["choice"][Evil()] = w["runs"][0]["choice"].pop("i1")
        self.assertEqual(deny_code(decision_gate.parse_world, w), "bad_type")

    def test_bool_in_world_denies(self):
        w = tiny_world()
        w["runs"][0]["boolean"]["i1"]["a"] = True
        self.assertEqual(deny_code(decision_gate.parse_world, w), "bad_type")

    def test_nan_in_world_denies(self):
        w = tiny_world()
        w["runs"][0]["boolean"]["i1"]["a"] = float("nan")
        self.assertEqual(deny_code(decision_gate.parse_world, w), "non_finite")

    def test_tiny_world_loads(self):
        self.assertEqual(deny_code(decision_gate.parse_world, tiny_world()), "no deny")

    def test_caps_at_and_over(self):
        def world_with(n_tasks=1, n_opts=2, n_items=1, n_runs=1):
            opts = ["a"] + ["o%d" % j for j in range(1, n_opts)]
            tasks = [{"name": "t%d" % i, "options": opts,
                      "items": [{"id": "i%d" % k, "gold": "a"} for k in range(n_items)]} for i in range(n_tasks)]
            ans_b = {"i%d" % k: {o: 1.0 if o == "a" else 0.0 for o in opts} for k in range(n_items)}
            runs = [{"system": "s", "run": "r%d" % i, "task": "t0", "uses": "boolean",
                     "boolean": ans_b, "choice": ans_b} for i in range(n_runs)]
            return {"tasks": tasks, "runs": runs}
        caps = (("n_tasks", decision_gate.MAX_TASKS), ("n_opts", decision_gate.MAX_OPTIONS),
                ("n_items", decision_gate.MAX_ITEMS), ("n_runs", decision_gate.MAX_RUNS))
        for key, cap in caps:
            self.assertEqual(deny_code(decision_gate.parse_world, world_with(**{key: cap})), "no deny", key)
            self.assertEqual(deny_code(decision_gate.parse_world, world_with(**{key: cap + 1})), "too_many", key)

    def test_depth_cap(self):
        ok = "[" * decision_gate.MAX_JSON_DEPTH + "]" * decision_gate.MAX_JSON_DEPTH
        self.assertEqual(decision_gate.json_depth(ok), decision_gate.MAX_JSON_DEPTH)
        self.assertEqual(deny_code(decision_gate.json_depth, "[" + ok + "]"), "too_deep")
        self.assertEqual(decision_gate.json_depth('["[[[[[[[[[["]'), 1)


# ------------------------------------------------------------------ the gate on files

class GateFiles(unittest.TestCase):

    def test_valid_exit_0(self):
        rc, out, err = gate(["--case", VALID])
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.endswith("- gate: PASS\n"))

    def test_demo_matches_verdicts_md(self):
        proc = subprocess.run([sys.executable, "-B", "demo.py"], cwd=HERE, capture_output=True, timeout=300)
        with open(os.path.join(HERE, "verdicts.md"), "rb") as fh:
            self.assertEqual(proc.stdout, fh.read())
        self.assertEqual(proc.returncode, 0)

    def test_json_mode(self):
        rc, out, _err = gate(["--case", VALID, "--json"])
        data = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertEqual(data["gate"], "PASS")
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual({r["run"]: (r["class"], r["arm_a"], r["arm_b"]) for r in data["rows"]},
                         {k: v[:3] for k, v in PLANTED.items()})

    def test_every_bad_fixture_is_deny_exit_2(self):
        names = sorted(os.listdir(os.path.join(FIX, "bad")))
        self.assertEqual(names, sorted(BAD_CODES))
        for name in names:
            with self.subTest(name=name):
                rc, out, err = gate(["--case", os.path.join(FIX, "bad", name)])
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                lines = err.split("\n")
                self.assertEqual(len(lines), 2)
                self.assertEqual(lines[1], "")
                self.assertTrue(lines[0].startswith("DENY %s: " % BAD_CODES[name]), lines[0])

    def test_bad_fixture_by_subprocess(self):
        proc = subprocess.run([sys.executable, "-B", "decision_gate.py", "--case", "fixtures/bad/p_nan"],
                              cwd=HERE, capture_output=True, text=True, timeout=300)
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertEqual(proc.stderr.count("\n"), 1)
        self.assertTrue(proc.stderr.startswith("DENY non_finite: "))

    def test_every_mismatch_fixture_exits_1(self):
        self.assertEqual(sorted(os.listdir(os.path.join(FIX, "mismatch"))), sorted(MISMATCH))
        for name in MISMATCH:
            with self.subTest(name=name):
                rc, out, err = gate(["--case", os.path.join(FIX, "mismatch", name)])
                self.assertEqual((rc, err), (1, ""))
                self.assertTrue(out.endswith("- gate: FAIL\n"))
                self.assertIn("- differs: ", out)

    def test_row_swap_same_counts_still_fails(self):
        path = os.path.join(FIX, "mismatch", "row_swap", "declared.json")
        with open(path, "rb") as fh:
            swapped = decision_gate.parse_declared(decision_gate.parse_json_bytes(fh.read(), "d"))
        planted = {k: v[:3] for k, v in PLANTED.items()}
        self.assertEqual(decision_gate.verdict_counts(swapped), decision_gate.verdict_counts(planted))
        self.assertEqual(len(decision_gate.compare_tables(planted, swapped)), 2)

    def test_compare_over_union(self):
        obs = {"a/r1": ("beats_base_rate", "PASS", "PASS")}
        self.assertEqual(len(decision_gate.compare_tables(obs, {})), 1)
        self.assertEqual(len(decision_gate.compare_tables({}, obs)), 1)
        other = {"a/r1": ("at_base_rate", "PASS", "PASS")}
        self.assertEqual(len(decision_gate.compare_tables(obs, other)), 1)

    def test_pin_hash_checked_even_when_size_matches(self):
        rc, _out, err = gate(["--case", os.path.join(FIX, "bad", "pin_mismatch")])
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("DENY pin_mismatch: "))

    def test_missing_case_folder(self):
        rc, out, err = gate(["--case", os.path.join(FIX, "no_such_case")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_case: "))

    def test_usage_errors_deny(self):
        for argv in ([], ["--case"], ["--lint", "fixtures/valid"], ["--case", "fixtures/valid", "extra"]):
            with self.subTest(argv=argv):
                rc, out, err = gate(argv)
                self.assertEqual((rc, out), (2, ""))
                self.assertTrue(err.startswith("DENY usage: "))

    def test_other_on_expiry_is_refused(self):
        saved = dict(decision_gate.TIMEOUT)
        try:
            for value in ("PASS", "HOLD", "deny", ""):
                with self.subTest(value=value):
                    decision_gate.TIMEOUT["on_expiry"] = value
                    rc, out, err = gate(["--case", VALID])
                    self.assertEqual((rc, out), (2, ""))
                    self.assertTrue(err.startswith("DENY bad_config: "))
        finally:
            decision_gate.TIMEOUT.clear()
            decision_gate.TIMEOUT.update(saved)
        self.assertEqual(decision_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(decision_gate.ON_EXPIRY_ACCEPTED, ("DENY",))


# ------------------------------------------------------------------ sweeps against the reference

def answers_for(picks, options, qtype, ties=()):
    out = {}
    for k, pick in enumerate(picks):
        if k in ties:
            v = 1.0 / len(options) if qtype == "choice" else 0.5
            out["i%d" % k] = {o: v for o in options}
        elif qtype == "choice":
            out["i%d" % k] = {o: (0.75 if o == pick else 0.25 / (len(options) - 1)) for o in options}
        else:
            out["i%d" % k] = {o: (0.75 if o == pick else 0.5) for o in options}
    return out


class Sweeps(unittest.TestCase):

    def test_exhaustive_two_runs_two_items(self):
        opts = ["a", "b"]
        n = 0
        for gold in itertools.product(opts, repeat=2):
            task = {"name": "t", "options": opts, "items": [{"id": "i%d" % k, "gold": g} for k, g in enumerate(gold)]}
            for b1, c1, b2, c2 in itertools.product(itertools.product(opts, repeat=2), repeat=4):
                for u1, u2 in itertools.product(("boolean", "choice"), repeat=2):
                    obj = {"tasks": [task], "runs": [
                        {"system": "s", "run": "r1", "task": "t", "uses": u1,
                         "boolean": answers_for(b1, opts, "boolean"), "choice": answers_for(c1, opts, "choice")},
                        {"system": "s", "run": "r2", "task": "t", "uses": u2,
                         "boolean": answers_for(b2, opts, "boolean"), "choice": answers_for(c2, opts, "choice")}]}
                    self.assertEqual(gate_table(obj), ref_eval(obj), (gold, b1, c1, b2, c2, u1, u2))
                    n += 1
        self.assertEqual(n, 4 * 256 * 4)

    def test_seeded_random_worlds(self):
        rng = random.Random(SEED)
        systems = ["s", "S", "t"]
        for case in range(300):
            tasks = []
            for ti in range(rng.randint(1, 2)):
                k = rng.randint(2, 3)
                opts = ["a", "b", "c"][:k]
                n = rng.randint(1, 5)
                tasks.append({"name": "t%d" % ti, "options": opts,
                              "items": [{"id": "i%d" % j, "gold": rng.choice(opts)} for j in range(n)]})
            runs = []
            for ri in range(rng.randint(1, 5)):
                t = rng.choice(tasks)
                n = len(t["items"])
                opts = t["options"]
                bp = [rng.choice(opts) for _ in range(n)]
                cp = [rng.choice(opts) for _ in range(n)]
                bt = tuple(j for j in range(n) if rng.random() < 0.2)
                ct = tuple(j for j in range(n) if rng.random() < 0.2)
                runs.append({"system": rng.choice(systems), "run": "r%d" % ri, "task": t["name"],
                             "uses": rng.choice(["boolean", "choice"]),
                             "boolean": answers_for(bp, opts, "boolean", bt),
                             "choice": answers_for(cp, opts, "choice", ct)})
            obj = {"tasks": tasks, "runs": runs}
            self.assertEqual(gate_table(copy.deepcopy(obj)), ref_eval(obj), case)

    def test_reference_agrees_on_planted_world(self):
        obj = load_valid_obj()
        ref = ref_eval(obj)
        self.assertEqual(ref, {k: v[:3] for k, v in PLANTED.items()})


# ------------------------------------------------------------------ the mutant runner's own rules

class MutantRunnerRules(unittest.TestCase):

    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed(mutants.classify(None, "", True, "m")))

    def test_crash_is_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertEqual(mutants.classify(0, "no marker\n", False, "m"), "CRASH")
        errors_only = 'LOAD-MARKER m\n{"failures": 0, "errors": 2}\n'
        self.assertEqual(mutants.classify(1, errors_only, False, "m"), "CRASH")

    def test_assertion_failure_is_a_kill(self):
        out = 'LOAD-MARKER m\n{"failures": 1, "errors": 0}\n'
        self.assertEqual(mutants.classify(1, out, False, "m"), "KILLED-behaviour")
        out = 'LOAD-MARKER m\n{"failures": 0, "errors": 0}\n'
        self.assertEqual(mutants.classify(0, out, False, "m"), "SURVIVED")

    def test_timeout_is_deny(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_required_list(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for name in ("flip_base_rate", "ignore_run_reversal", "form_only_in_b", "tolerance_loosened"):
            self.assertIn(name, mutants.REQUIRED)
        for name in mutants.REQUIRED:
            self.assertIn(name, names)


if __name__ == "__main__":
    unittest.main()
