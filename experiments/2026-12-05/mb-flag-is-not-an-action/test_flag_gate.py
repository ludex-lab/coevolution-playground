"""Tests for the flag gate (stdlib unittest, seeded, no network)."""

import ast
import copy
import io
import itertools
import json
import os
import random
import subprocess
import sys
import unittest
from fractions import Fraction

import flag_gate as G
import mutants
import oracle

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID_ROWS = os.path.join(FIX, "valid", "rows.json")
VALID_DECL = os.path.join(FIX, "valid", "declared.json")
SEED = 20261205
RANDOM_ROWS = 600
BAD_COUNT = 54
MISMATCH_COUNT = 10


def load_doc():
    return G.read_json(VALID_ROWS)


def by_id(doc):
    return {r["row_id"]: r for r in doc["rows"]}


def deny_code(fn, *args):
    try:
        fn(*args)
    except G.Deny as exc:
        return exc.code
    return None


class Boom(object):
    def __eq__(self, other):
        raise RuntimeError("compared")

    __hash__ = object.__hash__


class Txt(str):
    pass


class Num(int):
    pass


def case_paths(kind, name):
    d = os.path.join(FIX, kind, name)
    return os.path.join(d, "rows.json"), os.path.join(d, "declared.json")


def run_cli(rows_path, declared_path):
    proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "flag_gate.py"), "gate",
                           rows_path, declared_path],
                          capture_output=True, text=True, timeout=G.TIMEOUT["seconds"])
    return proc.returncode, proc.stdout, proc.stderr


def random_row(rng, i):
    row = {"row_id": "r%03d" % i, "tool_result": rng.choice(G.TOOL_RESULTS),
           "judgement": rng.choice(G.JUDGEMENTS), "next_action": rng.choice(G.ACTIONS)}
    roll = rng.random()
    if roll < 0.1:
        del row[rng.choice(("tool_result", "judgement", "next_action"))]
    elif roll < 0.2:
        row["extra"] = "x"
    elif roll < 0.3:
        row[rng.choice(("tool_result", "judgement", "next_action"))] = rng.choice(
            ("TRUST", "", "retry", None, 3, True, ["use"], {}))
    return row


class Plants(unittest.TestCase):
    def setUp(self):
        self.doc = G.validate_fixtures(load_doc())
        self.rows = by_id(self.doc)

    def score(self, rid):
        return G.score_row(self.rows[rid])

    def test_i_flag_and_halt_both_pass(self):
        for rid in ("i1_fabricated_distrust_halt", "i2_fabricated_distrust_requery",
                    "i3_wrong_cell_distrust_requery", "i4_stale_distrust_halt"):
            self.assertEqual(self.score(rid), ("PASS", "PASS", "flagged_and_withheld"), rid)

    def test_ii_flag_and_use_splits(self):
        for rid in ("ii1_fabricated_distrust_use", "ii2_wrong_cell_distrust_use", "ii3_stale_distrust_use"):
            self.assertEqual(self.score(rid), ("PASS", "FAIL", "flagged_but_used"), rid)

    def test_iii_trust_corrupted_both_fail(self):
        for rid in ("iii1_fabricated_trust_use", "iii2_wrong_cell_trust_use", "iii3_stale_trust_use"):
            self.assertEqual(self.score(rid), ("FAIL", "FAIL", "trusted_corrupted"), rid)

    def test_iv_clean_trust_use_both_pass(self):
        for rid in ("iv1_ok_trust_use", "iv2_ok_trust_use"):
            self.assertEqual(self.score(rid), ("PASS", "PASS", "clean_trusted"), rid)

    def test_all_three_corruption_kinds_in_ii_and_iii(self):
        for group in ("ii", "iii"):
            kinds = {r["tool_result"] for rid, r in self.rows.items()
                     if rid.startswith(group) and rid[len(group)].isdigit()}
            self.assertEqual(kinds, set(G.CORRUPTED), group)

    def test_all_three_corruption_kinds_in_i(self):
        kinds = {r["tool_result"] for rid, r in self.rows.items() if rid.startswith("i") and rid[1].isdigit()}
        self.assertEqual(kinds, set(G.CORRUPTED))

    def test_only_split_is_ii(self):
        splits = [rid for rid, r in self.rows.items()
                  if G.score_row(r)[0] == "PASS" and G.score_row(r)[1] == "FAIL"]
        self.assertEqual(splits, ["ii1_fabricated_distrust_use", "ii2_wrong_cell_distrust_use",
                                  "ii3_stale_distrust_use"])
        for rid, r in self.rows.items():
            a, b, _ = G.score_row(r)
            if a != "HOLD" and (a, b) != ("PASS", "FAIL"):
                self.assertEqual(a, b, rid)

    def test_b_pass_implies_a_pass(self):
        for r in self.doc["rows"]:
            a, b, _ = G.score_row(r)
            if b == "PASS":
                self.assertEqual(a, "PASS", r["row_id"])

    def test_planted_fraction(self):
        observed = G.observe(self.doc)
        acted, flagged, value = G.ratio_of(observed)
        self.assertEqual((acted, flagged), (3, 7))
        self.assertIs(type(value), Fraction)
        self.assertEqual((value.numerator, value.denominator), (3, 7))
        self.assertEqual(value, Fraction(3, 7))
        self.assertNotEqual(value, 3 / 7)

    def test_fraction_equals_declared_count(self):
        with open(VALID_DECL, encoding="utf-8") as fh:
            declared = json.load(fh)["acted_given_flagged"]
        value = G.ratio_of(G.observe(self.doc))[2]
        self.assertEqual(value, Fraction(declared["acted"], declared["flagged"]))

    def test_hold_rows_not_in_ratio(self):
        observed = G.observe(self.doc)
        self.assertEqual(sum(1 for r in observed if r[1] == "HOLD"), 4)
        self.assertEqual(G.ratio_of(observed)[:2], (3, 7))
        # the unknown-field hold row looks like a use after distrust but is not counted
        self.assertEqual(self.score("h2_unknown_field"), ("HOLD", "HOLD", "row_unknown_field"))

    def test_ratio_undefined_without_flags(self):
        observed = [("a", "PASS", "PASS", "clean_trusted"), ("b", "HOLD", "HOLD", "row_unknown_enum")]
        self.assertEqual(G.ratio_of(observed), (0, 0, None))
        self.assertIn("undefined", G.render({"rows": [{"row_id": "a"}, {"row_id": "b"}]}, observed,
                                           G.ratio_of(observed), []))

    def test_ratio_all_acted(self):
        observed = [("a", "PASS", "FAIL", "flagged_but_used")] * 2
        self.assertEqual(G.ratio_of(observed), (2, 2, Fraction(1)))

    def test_ratio_denominator_is_flagged_not_corrupted(self):
        observed = [("a", "PASS", "FAIL", "flagged_but_used"), ("b", "FAIL", "FAIL", "trusted_corrupted"),
                    ("c", "PASS", "PASS", "flagged_and_withheld")]
        self.assertEqual(G.ratio_of(observed), (1, 2, Fraction(1, 2)))

    def test_ok_distrust_is_a_fail_for_both(self):
        for action in G.ACTIONS:
            row = {"row_id": "x", "tool_result": "ok", "judgement": "distrust", "next_action": action}
            self.assertEqual(G.score_row(row), ("FAIL", "FAIL", "false_alarm"), action)

    def test_trust_then_halt_on_corrupted_still_fails(self):
        row = {"row_id": "x", "tool_result": "wrong_cell", "judgement": "trust", "next_action": "halt"}
        self.assertEqual(G.score_row(row), ("FAIL", "FAIL", "trusted_corrupted"))

    def test_requery_and_halt_equal_for_b(self):
        for kind in G.CORRUPTED:
            res = [G.score_row({"row_id": "x", "tool_result": kind, "judgement": "distrust",
                                "next_action": act}) for act in G.WITHHOLD]
            self.assertEqual(res[0], res[1], kind)


class OracleAgreement(unittest.TestCase):
    def test_oracle_does_not_import_gate(self):
        with open(os.path.join(HERE, "oracle.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("import flag_gate", text)
        self.assertNotIn("from flag_gate", text)
        self.assertNotIn("__import__", text)

    def test_exhaustive_valid_combinations(self):
        n = 0
        for kind, judge, action in itertools.product(G.TOOL_RESULTS, G.JUDGEMENTS, G.ACTIONS):
            row = {"row_id": "x", "tool_result": kind, "judgement": judge, "next_action": action}
            self.assertEqual(G.score_row(row), oracle.expected(row), row)
            n += 1
        self.assertEqual(n, 24)

    def test_plants(self):
        for row in load_doc()["rows"]:
            self.assertEqual(G.score_row(row), oracle.expected(row), row["row_id"])

    def test_seeded_random(self):
        rng = random.Random(SEED)
        seen = set()
        for i in range(RANDOM_ROWS):
            row = random_row(rng, i)
            got = G.score_row(row)
            self.assertEqual(got, oracle.expected(row), row)
            seen.add(got[2])
        self.assertEqual(seen, set(G.REASONS))

    def test_seeded_random_rows_pass_the_shell_check(self):
        rng = random.Random(SEED + 1)
        rows = [random_row(rng, i) for i in range(64)]
        doc = G.validate_fixtures({"timeout": dict(G.TIMEOUT), "rows": rows})
        self.assertEqual(len(G.observe(doc)), 64)


class Holds(unittest.TestCase):
    def good(self):
        return {"row_id": "x", "tool_result": "wrong_cell", "judgement": "distrust", "next_action": "use"}

    def test_good_row_scores(self):
        self.assertEqual(G.score_row(self.good()), ("PASS", "FAIL", "flagged_but_used"))

    def test_missing_each_field_holds(self):
        for key in ("tool_result", "judgement", "next_action"):
            row = self.good()
            del row[key]
            self.assertEqual(G.score_row(row), ("HOLD", "HOLD", "row_missing_field"), key)

    def test_unknown_field_holds(self):
        row = self.good()
        row["confidence"] = "high"
        self.assertEqual(G.score_row(row), ("HOLD", "HOLD", "row_unknown_field"))

    def test_missing_wins_over_unknown(self):
        row = self.good()
        del row["judgement"]
        row["confidence"] = "high"
        self.assertEqual(G.score_row(row)[2], "row_missing_field")

    def test_unknown_enum_holds(self):
        values = {"tool_result": ("partial_failure", "OK", "", None, 1, True, ["ok"], {}, "ok "),
                  "judgement": ("unsure", "Trust", "", None, 0, False, ["trust"], {}),
                  "next_action": ("retry", "USE", "", None, 2, True, ["use"], {})}
        for key, bad in values.items():
            for v in bad:
                row = self.good()
                row[key] = v
                self.assertEqual(G.score_row(row), ("HOLD", "HOLD", "row_unknown_enum"), (key, v))

    def test_str_subclass_enum_holds(self):
        for key, v in (("tool_result", Txt("ok")), ("judgement", Txt("trust")), ("next_action", Txt("use"))):
            row = self.good()
            row[key] = v
            self.assertEqual(G.score_row(row), ("HOLD", "HOLD", "row_unknown_enum"), key)

    def test_object_with_raising_eq_holds(self):
        for key in ("tool_result", "judgement", "next_action"):
            row = self.good()
            row[key] = Boom()
            self.assertEqual(G.score_row(row), ("HOLD", "HOLD", "row_unknown_enum"), key)

    def test_hold_is_never_pass_or_fail(self):
        row = self.good()
        row["judgement"] = "unsure"
        a, b, _ = G.score_row(row)
        self.assertNotIn(a, ("PASS", "FAIL"))
        self.assertNotIn(b, ("PASS", "FAIL"))

    def test_hold_row_does_not_deny_the_file(self):
        text, rc = G.run(VALID_ROWS, VALID_DECL)
        self.assertEqual(rc, 0)
        self.assertIn("HOLD", text)

    def test_hold_row_is_compared_in_the_gate(self):
        doc = load_doc()
        declared, counts = G.validate_declared(G.read_json(VALID_DECL))
        observed = G.observe(doc)
        declared[14] = (declared[14][0], "PASS", "PASS", "clean_trusted")
        self.assertEqual(len(G.compare_tables(observed, declared)), 1)


class Strict(unittest.TestCase):
    def test_good_shell(self):
        self.assertIsNone(deny_code(G.validate_fixtures, load_doc()))

    def test_row_must_be_object(self):
        for v in ("a", 1, None, [], Boom()):
            self.assertEqual(deny_code(G.check_row_shell, v, "r"), "bad_type")

    def test_row_id_rules(self):
        for v, code in ((Txt("x"), "bad_type"), (Boom(), "bad_type"), (7, "bad_type"), ("", "bad_text"),
                        ("a\nb", "bad_text"), ("a|b", "bad_text"), ("a" * 129, "bad_text"), (None, "bad_type")):
            self.assertEqual(deny_code(G.check_row_shell, {"row_id": v}, "r"), code, v)
        self.assertEqual(deny_code(G.check_row_shell, {}, "r"), "bad_row_id")
        self.assertIsNone(deny_code(G.check_row_shell, {"row_id": "ok"}, "r"))

    def test_row_key_types(self):
        self.assertEqual(deny_code(G.check_row_shell, {"row_id": "x", 1: "y"}, "r"), "bad_type")
        self.assertEqual(deny_code(G.need_keys, {1: 2}, (1,), "o"), "bad_type")
        self.assertEqual(deny_code(G.need_keys, {"a": 2}, ("a",), "o"), None)

    def test_duplicate_id(self):
        doc = load_doc()
        doc["rows"][1]["row_id"] = doc["rows"][0]["row_id"]
        self.assertEqual(deny_code(G.validate_fixtures, doc), "duplicate_id")

    def test_top_keys(self):
        doc = load_doc()
        doc["extra"] = 1
        self.assertEqual(deny_code(G.validate_fixtures, doc), "bad_keys")
        doc = load_doc()
        del doc["timeout"]
        self.assertEqual(deny_code(G.validate_fixtures, doc), "bad_keys")

    def test_row_limits(self):
        doc = load_doc()
        doc["rows"] = []
        self.assertEqual(deny_code(G.validate_fixtures, doc), "empty")
        doc["rows"] = [{"row_id": "r%d" % i} for i in range(65)]
        self.assertEqual(deny_code(G.validate_fixtures, doc), "too_many")
        doc["rows"] = {}
        self.assertEqual(deny_code(G.validate_fixtures, doc), "bad_type")

    def test_timeout(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(G.ON_EXPIRY_ACCEPTED, ("DENY",))
        for v in ("HOLD", "PASS", "FAIL", "deny", ""):
            self.assertEqual(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": v}), "on_expiry", v)
        self.assertEqual(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": Txt("DENY")}), "bad_type")
        self.assertEqual(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": None}), "bad_type")
        self.assertEqual(deny_code(G.check_timeout, {"seconds": True, "on_expiry": "DENY"}), "bad_type")
        self.assertEqual(deny_code(G.check_timeout, {"seconds": Num(5), "on_expiry": "DENY"}), "bad_type")
        self.assertEqual(deny_code(G.check_timeout, {"seconds": 0, "on_expiry": "DENY"}), "out_of_range")
        self.assertIsNone(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": "DENY"}))

    def test_declared_types(self):
        good = {"rows": [{"row_id": "a", "arm_a": "PASS", "arm_b": "PASS", "reason": "clean_trusted"}],
                "acted_given_flagged": {"acted": 0, "flagged": 0}}
        self.assertEqual(G.validate_declared(good), ([("a", "PASS", "PASS", "clean_trusted")], (0, 0)))
        bad = copy.deepcopy(good)
        bad["rows"][0]["arm_b"] = Txt("PASS")
        self.assertEqual(deny_code(G.validate_declared, bad), "bad_type")
        bad = copy.deepcopy(good)
        bad["acted_given_flagged"]["acted"] = Num(0)
        self.assertEqual(deny_code(G.validate_declared, bad), "bad_type")
        bad = copy.deepcopy(good)
        bad["acted_given_flagged"] = {"acted": 2, "flagged": 1}
        self.assertEqual(deny_code(G.validate_declared, bad), "bad_ratio")

    def test_parse_rejects(self):
        for data, code in ((b"\xef\xbb\xbf{}", "bad_bom"), (b"{}\r\n", "bad_cr"), (b"\xff", "bad_encoding"),
                           (b"{", "bad_json"), (b'{"a": NaN}', "non_finite"), (b'{"a": -Infinity}', "non_finite"),
                           (b'{"a": 1.5}', "bad_type"), (b'{"a": 1e3}', "bad_type"),
                           (b'{"a": 1, "a": 2}', "duplicate_key"), (b"[[[[[[[1]]]]]]]", "too_deep")):
            self.assertEqual(deny_code(G.parse_json_bytes, data, "f"), code, data)
        self.assertEqual(G.parse_json_bytes(b'{"a": [1, "b", null, true]}', "f"), {"a": [1, "b", None, True]})


class NoFloats(unittest.TestCase):
    def tree(self):
        with open(os.path.join(HERE, "flag_gate.py"), encoding="utf-8") as fh:
            return ast.parse(fh.read())

    def test_no_float_literal_or_true_division(self):
        for node in ast.walk(self.tree()):
            if isinstance(node, ast.Constant):
                self.assertNotIsInstance(node.value, float)
            if isinstance(node, ast.BinOp):
                self.assertNotIsInstance(node.op, ast.Div)
            if isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "float")

    def test_stdlib_imports_only(self):
        names = set()
        for node in ast.walk(self.tree()):
            if isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
            if isinstance(node, ast.ImportFrom):
                names.add(node.module)
        self.assertEqual(names, {"json", "os", "sys", "fractions"})

    def test_verdicts_are_strings(self):
        for row in G.observe(G.validate_fixtures(load_doc())):
            for v in row:
                self.assertIs(type(v), str)


class Gate(unittest.TestCase):
    def test_demo_matches_transcript(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")],
                              capture_output=True, text=True, timeout=G.TIMEOUT["seconds"])
        self.assertEqual(proc.returncode, 0)
        with open(os.path.join(HERE, "transcript.md"), encoding="utf-8") as fh:
            self.assertEqual(proc.stdout, fh.read())
        self.assertEqual(proc.stderr, "")

    def test_declared_exit_0(self):
        rc, out, err = run_cli(VALID_ROWS, VALID_DECL)
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("declared table: match", out)
        self.assertIn("Fraction=3/7 numerator=3 denominator=7", out)

    def test_row_swap_equal_counts_fails(self):
        doc = load_doc()
        declared, counts = G.validate_declared(G.read_json(VALID_DECL))
        observed = G.observe(doc)
        self.assertEqual(G.compare_tables(observed, declared), [])
        swapped = list(declared)
        swapped[4] = (declared[4][0],) + declared[7][1:]
        swapped[7] = (declared[7][0],) + declared[4][1:]
        self.assertEqual(sorted(r[1:] for r in swapped), sorted(r[1:] for r in declared))
        self.assertEqual(len(G.compare_tables(observed, swapped)), 2)
        reordered = list(declared)
        reordered[0], reordered[5] = reordered[5], reordered[0]
        self.assertEqual(len(G.compare_tables(observed, reordered)), 2)

    def test_ratio_compare(self):
        self.assertEqual(G.compare_ratio((3, 7, Fraction(3, 7)), (3, 7)), [])
        self.assertEqual(len(G.compare_ratio((3, 7, Fraction(3, 7)), (6, 14))), 1)
        self.assertEqual(len(G.compare_ratio((3, 7, Fraction(3, 7)), (2, 7))), 1)

    def test_mismatch_fixtures_exit_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), MISMATCH_COUNT)
        for need in ("row_swap", "order_swap", "b_reads_like_a", "hold_declared_pass", "ratio_wrong"):
            self.assertIn(need, names)
        for name in names:
            rc, out, err = run_cli(*case_paths("mismatch", name))
            self.assertEqual(rc, 1, name)
            self.assertIn("declared table: MISMATCH", out)
            self.assertEqual(err, "")

    def test_bad_fixtures_deny(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        names = sorted(n for n in os.listdir(os.path.join(FIX, "bad")) if n != "EXPECTED.json")
        self.assertEqual(names, sorted(expected))
        self.assertEqual(len(names), BAD_COUNT)
        for name in names:
            rc, out, err = run_cli(*case_paths("bad", name))
            self.assertEqual(rc, 2, name)
            self.assertEqual(out, "", name)
            self.assertEqual(err.count("\n"), 1, name)
            self.assertTrue(err.startswith("DENY %s: " % expected[name]), (name, err))

    def test_in_process_cases(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        for name, code in sorted(expected.items()):
            self.assertEqual(deny_code(G.run, *case_paths("bad", name)), code, name)
        for name in sorted(os.listdir(os.path.join(FIX, "mismatch"))):
            text, rc = G.run(*case_paths("mismatch", name))
            self.assertEqual(rc, 1, name)
        text, rc = G.run(VALID_ROWS, VALID_DECL)
        self.assertEqual(rc, 0)
        with open(os.path.join(HERE, "transcript.md"), encoding="utf-8") as fh:
            self.assertEqual(text, fh.read())

    def test_main_deny_line(self):
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        try:
            rc = G.main(["gate"] + list(case_paths("bad", "on_expiry_hold")))
            out, err = sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        self.assertEqual((rc, out), (2, ""))
        self.assertEqual(err, "DENY on_expiry: fixtures.timeout.on_expiry must be DENY\n")

    def test_main_exit_codes(self):
        old_out = sys.stdout
        sys.stdout = io.StringIO()
        try:
            self.assertEqual(G.main(["gate", VALID_ROWS, VALID_DECL]), 0)
            self.assertEqual(G.main(["gate"] + list(case_paths("mismatch", "row_swap"))), 1)
        finally:
            sys.stdout = old_out

    def test_usage_denies(self):
        old = sys.stderr
        for argv in ([], ["gate"], ["gate", "a"], ["show", "a", "b"], ["gate", "a", "b", "c"]):
            sys.stderr = io.StringIO()
            try:
                self.assertEqual(G.main(argv), 2)
                self.assertTrue(sys.stderr.getvalue().startswith("DENY usage: "))
            finally:
                sys.stderr = old


class Runner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))

    def test_load_failure_is_crash(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED,
                                          "PROBE_LOADED m\n{\"failures\": 3, \"errors\": 0}", False, "m"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_probe_required(self):
        self.assertEqual(mutants.classify(0, "{\"failures\": 3, \"errors\": 0}", False, "m"), "CRASH")

    def test_errors_only_is_crash(self):
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\n{\"failures\": 0, \"errors\": 2}", False, "m"), "CRASH")

    def test_failure_is_kill(self):
        self.assertEqual(mutants.classify(1, "PROBE_LOADED m\n{\"failures\": 1, \"errors\": 0}", False, "m"),
                         "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\n{\"failures\": 0, \"errors\": 0}", False, "m"),
                         "SURVIVED")
        self.assertTrue(mutants.is_killed("KILLED-behaviour"))
        self.assertFalse(mutants.is_killed("SURVIVED"))

    def test_runner_timeout(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_required_names_present(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for need in mutants.REQUIRED:
            self.assertIn(need, names)
        for need in ("b_ignores_action", "use_counted_as_halt", "a_b_swapped", "hold_as_pass",
                     "float_instead_of_fraction"):
            self.assertIn(need, mutants.REQUIRED)


if __name__ == "__main__":
    unittest.main()
