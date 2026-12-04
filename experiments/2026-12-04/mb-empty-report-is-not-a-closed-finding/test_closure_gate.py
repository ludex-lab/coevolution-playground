"""Tests for the closure gate (stdlib unittest, seeded, no network)."""

import copy
import io
import json
import os
import random
import subprocess
import sys
import unittest

import closure_gate as G
import mutants
import oracle

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
SEED = 20261204
RANDOM_ROWS = 600
REPORT_FIELDS = ("after_report_lists", "file_selected", "scan_completed", "display_filter_hides")


def load_world():
    with open(os.path.join(VALID, "world.json"), "rb") as fh:
        return G.parse_json_bytes(fh.read(), "world.json")


def by_id(world):
    return {r["finding_id"]: r for r in world["rows"]}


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


def run_cli(case):
    proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "closure_gate.py"), "--case", case],
                          capture_output=True, text=True, timeout=G.TIMEOUT["seconds"])
    return proc.returncode, proc.stdout, proc.stderr


def random_row(rng, i):
    rec = (True, False, None)
    return {"finding_id": "r%03d" % i, "file": "f%d.c" % i, "before_found": True,
            "after_report_lists": rng.random() < 0.2, "file_selected": rng.choice(rec),
            "scan_completed": rng.choice(rec), "display_filter_hides": rng.choice(rec),
            "identity_tracked": rng.choice(("gone", "present", None)),
            "source_says_fixed": rng.random() < 0.5}


class Plants(unittest.TestCase):
    def setUp(self):
        self.world = G.validate_world(load_world())
        self.rows = by_id(self.world)

    def verdicts(self, fid):
        row = self.rows[fid]
        return G.arm_a(row)[0], G.arm_b(row)

    def test_i_real_repair_both_closed(self):
        self.assertEqual(self.verdicts("f1_real_repair"), ("CLOSED", ("CLOSED", "evidence_complete")))

    def test_ii_not_selected_splits(self):
        self.assertEqual(self.verdicts("f2_not_selected"), ("CLOSED", ("HOLD", "selection_unproven")))

    def test_iii_display_filtered_splits(self):
        self.assertEqual(self.verdicts("f3_display_filtered"), ("CLOSED", ("HOLD", "display_unproven")))

    def test_iv_unchanged_control_not_closed(self):
        a, b = self.verdicts("f4_unchanged_control")
        self.assertEqual(a, "CLOSED")
        self.assertEqual(b, ("REOPEN", "identity_still_present"))

    def test_iv_is_paired_with_i(self):
        r1, r4 = self.rows["f1_real_repair"], self.rows["f4_unchanged_control"]
        for k in REPORT_FIELDS:
            self.assertIs(r1[k], r4[k], k)
        self.assertEqual((r1["identity_tracked"], r1["source_says_fixed"]), ("gone", True))
        self.assertEqual((r4["identity_tracked"], r4["source_says_fixed"]), ("present", False))

    def test_v_scan_incomplete_holds(self):
        self.assertEqual(self.verdicts("f5_scan_incomplete"), ("CLOSED", ("HOLD", "completion_unproven")))

    def test_still_listed_both_open(self):
        for fid in ("f6_still_listed", "f10_listed_unscanned"):
            self.assertEqual(self.verdicts(fid), ("OPEN", ("OPEN", "still_listed")))

    def test_missing_records_hold(self):
        self.assertEqual(self.verdicts("f7_no_identity_record")[1], ("HOLD", "identity_unproven"))
        self.assertEqual(self.verdicts("f8_selection_unrecorded")[1], ("HOLD", "selection_unproven"))
        self.assertEqual(self.verdicts("f9_filter_unrecorded")[1], ("HOLD", "display_unproven"))

    def test_b_never_closes_unchanged_source_on_plants(self):
        for row in self.world["rows"]:
            if G.arm_b(row)[0] == "CLOSED":
                self.assertIs(row["source_says_fixed"], True, row["finding_id"])

    def test_a_closes_unchanged_source(self):
        bad = [r["finding_id"] for r in self.world["rows"]
               if G.arm_a(r)[0] == "CLOSED" and not r["source_says_fixed"]]
        self.assertEqual(bad, ["f2_not_selected", "f3_display_filtered", "f4_unchanged_control"])

    def test_b_ignores_source_says_fixed(self):
        for row in self.world["rows"]:
            for flip in (True, False):
                r = dict(row, source_says_fixed=flip)
                self.assertEqual(G.arm_b(r), G.arm_b(row), row["finding_id"])

    def test_b_ignores_source_on_random_rows(self):
        rng = random.Random(SEED + 1)
        for i in range(200):
            row = random_row(rng, i)
            self.assertEqual(G.arm_b(dict(row, source_says_fixed=True)),
                             G.arm_b(dict(row, source_says_fixed=False)))

    def test_hold_never_closed_any_false_record(self):
        base = dict(self.rows["f1_real_repair"])
        for field, bad_values in (("file_selected", (False, None)), ("scan_completed", (False, None)),
                                  ("display_filter_hides", (True, None)), ("identity_tracked", (None,))):
            for v in bad_values:
                self.assertEqual(G.arm_b(dict(base, **{field: v}))[0], "HOLD", (field, v))


class OracleAgreement(unittest.TestCase):
    def test_oracle_does_not_import_gate(self):
        with open(os.path.join(HERE, "oracle.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("import closure_gate", text)
        self.assertNotIn("from closure_gate", text)
        self.assertNotIn("__import__", text)

    def test_plants(self):
        for row in G.validate_world(load_world())["rows"]:
            self.assertEqual(G.arm_b(row), oracle.expected_b(row), row["finding_id"])
            self.assertEqual(G.arm_a(row)[0], oracle.expected_a(row))

    def test_seeded_random(self):
        rng = random.Random(SEED)
        rows = [random_row(rng, i) for i in range(RANDOM_ROWS)]
        G.validate_world({"timeout": dict(G.TIMEOUT), "rows": rows[:64]})
        seen = set()
        for row in rows:
            G.check_row(row, "random")
            self.assertEqual(G.arm_b(row), oracle.expected_b(row), row)
            self.assertEqual(G.arm_a(row)[0], oracle.expected_a(row))
            seen.add(G.arm_b(row)[1])
        self.assertEqual(seen, set(G.REASONS))


class Strict(unittest.TestCase):
    def good_row(self):
        return copy.deepcopy(load_world()["rows"][0])

    def code_for(self, key, value):
        row = self.good_row()
        row[key] = value
        return deny_code(G.check_row, row, "r")

    def test_good_row(self):
        self.assertIsNone(deny_code(G.check_row, self.good_row(), "r"))

    def test_record_types(self):
        for key in G.RECORD_BOOLS:
            for v in (1, 0, 1.0, float("nan"), float("inf"), "true", [], Boom(), Num(1)):
                self.assertEqual(self.code_for(key, v), "bad_type", (key, v))
            for v in (True, False, None):
                self.assertIsNone(self.code_for(key, v), (key, v))

    def test_strict_bools(self):
        for key in G.STRICT_BOOLS:
            for v in (None, 1, 0, float("nan"), "true", Boom()):
                self.assertEqual(self.code_for(key, v), "bad_type", (key, v))

    def test_identity(self):
        self.assertEqual(self.code_for("identity_tracked", Txt("gone")), "bad_type")
        self.assertEqual(self.code_for("identity_tracked", True), "bad_type")
        self.assertEqual(self.code_for("identity_tracked", Boom()), "bad_type")
        self.assertEqual(self.code_for("identity_tracked", "GONE"), "bad_identity")
        self.assertIsNone(self.code_for("identity_tracked", None))

    def test_text_fields(self):
        for key in ("finding_id", "file"):
            self.assertEqual(self.code_for(key, Txt("x")), "bad_type")
            self.assertEqual(self.code_for(key, Boom()), "bad_type")
            self.assertEqual(self.code_for(key, 7), "bad_type")
            self.assertEqual(self.code_for(key, ""), "bad_text")
            self.assertEqual(self.code_for(key, "a\nb"), "bad_text")

    def test_keys(self):
        row = self.good_row()
        row["extra"] = 1
        self.assertEqual(deny_code(G.check_row, row, "r"), "bad_keys")
        row = self.good_row()
        del row["file_selected"]
        self.assertEqual(deny_code(G.check_row, row, "r"), "bad_keys")
        row = self.good_row()
        row[Txt("file")] = row.pop("file")
        self.assertEqual(deny_code(G.check_row, row, "r"), "bad_type")
        row = self.good_row()
        row[1] = row.pop("file")
        self.assertEqual(deny_code(G.check_row, row, "r"), "bad_type")

    def test_duplicate_id(self):
        world = load_world()
        world["rows"][1]["finding_id"] = world["rows"][0]["finding_id"]
        self.assertEqual(deny_code(G.validate_world, world), "duplicate_id")

    def test_before_found(self):
        self.assertEqual(self.code_for("before_found", False), "not_found_before")

    def test_timeout(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(G.ON_EXPIRY_ACCEPTED, ("DENY",))
        for v in ("HOLD", "CLOSED", "deny", "OPEN", ""):
            self.assertEqual(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": v}), "on_expiry", v)
        self.assertEqual(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": Txt("DENY")}), "bad_type")
        self.assertEqual(deny_code(G.check_timeout, {"seconds": True, "on_expiry": "DENY"}), "bad_type")
        self.assertIsNone(deny_code(G.check_timeout, {"seconds": 300, "on_expiry": "DENY"}))

    def test_declared_types(self):
        good = {"rows": [{"finding_id": "a", "arm_a": "OPEN", "arm_b": "OPEN", "arm_b_reason": "still_listed"}]}
        self.assertEqual(G.validate_declared(good), [("a", "OPEN", "OPEN", "still_listed")])
        bad = copy.deepcopy(good)
        bad["rows"][0]["arm_b"] = Txt("OPEN")
        self.assertEqual(deny_code(G.validate_declared, bad), "bad_type")


class Gate(unittest.TestCase):
    def test_demo_matches_verdicts_md(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")],
                              capture_output=True, text=True, timeout=G.TIMEOUT["seconds"])
        self.assertEqual(proc.returncode, 0)
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(proc.stdout, fh.read())
        self.assertEqual(proc.stderr, "")

    def test_row_swap_equal_counts_fails(self):
        world, declared = G.read_case(VALID)
        observed = G.observe(world)
        self.assertEqual(G.compare_tables(observed, declared), [])
        swapped = list(declared)
        swapped[1] = (declared[1][0],) + declared[2][1:]
        swapped[2] = (declared[2][0],) + declared[1][1:]
        self.assertEqual(sorted(r[1:] for r in swapped), sorted(r[1:] for r in declared))
        self.assertEqual(len(G.compare_tables(observed, swapped)), 2)
        reordered = list(declared)
        reordered[0], reordered[3] = reordered[3], reordered[0]
        self.assertEqual(len(G.compare_tables(observed, reordered)), 2)

    def test_mismatch_fixtures_exit_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), 7)
        for name in names:
            rc, out, err = run_cli(os.path.join(FIX, "mismatch", name))
            self.assertEqual(rc, 1, name)
            self.assertIn("declared table: MISMATCH", out)
            self.assertEqual(err, "")

    def test_bad_fixtures_deny(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        names = sorted(n for n in os.listdir(os.path.join(FIX, "bad")) if n != "EXPECTED.json")
        self.assertEqual(names, sorted(expected))
        self.assertEqual(len(names), 50)
        for name in names:
            rc, out, err = run_cli(os.path.join(FIX, "bad", name))
            self.assertEqual(rc, 2, name)
            self.assertEqual(out, "", name)
            self.assertEqual(err.count("\n"), 1, name)
            self.assertTrue(err.startswith("DENY %s: " % expected[name]), (name, err))

    def test_in_process_cases(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        for name, code in sorted(expected.items()):
            self.assertEqual(deny_code(G.run, os.path.join(FIX, "bad", name)), code, name)
        for name in sorted(os.listdir(os.path.join(FIX, "mismatch"))):
            text, rc = G.run(os.path.join(FIX, "mismatch", name))
            self.assertEqual(rc, 1, name)
        text, rc = G.run(VALID)
        self.assertEqual(rc, 0)
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(text, fh.read())

    def test_main_deny_line(self):
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        try:
            rc = G.main(["--case", os.path.join(FIX, "bad", "pin_mismatch")])
            out, err = sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        self.assertEqual((rc, out), (2, ""))
        self.assertEqual(err, "DENY pin_mismatch: world.json does not match its pin\n")

    def test_usage_denies(self):
        old = sys.stderr
        sys.stderr = io.StringIO()
        try:
            self.assertEqual(G.main([]), 2)
            self.assertTrue(sys.stderr.getvalue().startswith("DENY usage: "))
        finally:
            sys.stderr = old


class Runner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")

    def test_load_failure_is_crash(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "PROBE_LOADED m\n{\"failures\": 3, \"errors\": 0}", False, "m"), "CRASH")

    def test_probe_required(self):
        self.assertEqual(mutants.classify(0, "{\"failures\": 3, \"errors\": 0}", False, "m"), "CRASH")

    def test_errors_only_is_crash(self):
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\n{\"failures\": 0, \"errors\": 2}", False, "m"), "CRASH")

    def test_failure_is_kill(self):
        self.assertEqual(mutants.classify(1, "PROBE_LOADED m\n{\"failures\": 1, \"errors\": 0}", False, "m"), "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\n{\"failures\": 0, \"errors\": 0}", False, "m"), "SURVIVED")

    def test_runner_timeout(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})


if __name__ == "__main__":
    unittest.main()
