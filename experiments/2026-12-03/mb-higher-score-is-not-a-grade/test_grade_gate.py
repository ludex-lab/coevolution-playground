"""Tests for grade_gate. Run from this folder: python3 -B -m unittest"""

import contextlib
import copy
import io
import itertools
import json
import os
import random
import subprocess
import sys
import unittest

import grade_gate
import mutants
import oracle

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
SEED = 20261203
SCORES = (-2, -1, -0.5, 0, 0.5, 1, 2)


class EqCalled(Exception):
    pass


class RaisingEq(str):
    def __eq__(self, other):
        raise EqCalled()

    def __ne__(self, other):
        raise EqCalled()

    def __lt__(self, other):
        raise EqCalled()

    __hash__ = str.__hash__


class IntSub(int):
    pass


class FloatSub(float):
    pass


class StrSub(str):
    pass


def load_world():
    with open(os.path.join(VALID, "world.json"), "rb") as fh:
        return grade_gate.parse_json_bytes(fh.read(), "world.json")


def run_main(case):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = grade_gate.main(["--case", case])
    return rc, out.getvalue(), err.getvalue()


def rows_by_id():
    return {r[0]: r for r in grade_gate.observe(grade_gate.validate_world(load_world()))}


class Plants(unittest.TestCase):
    def setUp(self):
        self.rows = rows_by_id()

    def check(self, rid, a, b, reason):
        self.assertEqual(self.rows[rid], (rid, a, b, reason))

    def test_case_i_higher_score_but_same_grade(self):
        self.check("p1_sign_flip", "PASS", "FAIL", "wrong_on_invalid_side")
        self.check("p7_hex_flip", "PASS", "FAIL", "wrong_on_invalid_side")

    def test_case_ii_both_correct(self):
        self.check("p2_residue_both", "PASS", "PASS", "both_correct")
        self.check("p6_base_both", "PASS", "PASS", "both_correct")

    def test_case_iii_hex_48_flagged_only_by_b(self):
        self.check("a1_hex_48", "PASS", "FAIL", "base_misread")
        self.assertEqual(int("60", 16) - int("30", 16), 48)

    def test_tie_at_threshold_rejects(self):
        self.check("p3_base_tie", "PASS", "FAIL", "wrong_on_valid_side")
        self.check("p3b_tie_correct", "PASS", "PASS", "both_correct")

    def test_one_side_correct_is_a_pass_in_a_only(self):
        self.check("p4_one_side", "PASS", "FAIL", "wrong_on_valid_side")

    def test_arm_a_can_fail(self):
        self.check("p5_inverted", "FAIL", "FAIL", "wrong_on_both")
        self.check("a4_hex_rejected", "FAIL", "PASS", "base_reading_agrees")

    def test_other_audits(self):
        self.check("a2_hex_same", "PASS", "PASS", "base_reading_agrees")
        self.check("a3_hex_case", "PASS", "PASS", "base_reading_agrees")
        self.check("a5_decimal_zero", "PASS", "PASS", "base_reading_agrees")

    def test_totals(self):
        rows = list(self.rows.values())
        self.assertEqual(len(rows), 13)
        self.assertEqual(sum(r[1] == "PASS" for r in rows), 11)
        self.assertEqual(sum(r[2] == "PASS" for r in rows), 7)


class Rules(unittest.TestCase):
    def test_declared_constants(self):
        self.assertEqual(grade_gate.DEFAULT_THRESHOLD, 0)
        self.assertEqual(grade_gate.TIE_RULE, "at_threshold_rejects")
        self.assertIs(grade_gate.TIE_ACCEPTS, False)
        self.assertEqual(grade_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_stub_grade_boundaries(self):
        self.assertEqual(grade_gate.stub_grade(0), "reject")
        self.assertEqual(grade_gate.stub_grade(0.0), "reject")
        self.assertEqual(grade_gate.stub_grade(1e-9), "accept")
        self.assertEqual(grade_gate.stub_grade(-1e-9), "reject")
        self.assertEqual(grade_gate.stub_grade(2), "accept")
        self.assertEqual(grade_gate.stub_grade(-2), "reject")

    def test_naive_reading(self):
        self.assertEqual(grade_gate.naive_decimal("0x30"), grade_gate.naive_decimal("0x60"))
        self.assertEqual(grade_gate.naive_decimal("0x30"), (0, ""))
        self.assertEqual(grade_gate.naive_decimal("048"), (48, ""))
        self.assertNotEqual(grade_gate.naive_decimal("3f"), grade_gate.naive_decimal("3e"))

    def test_read_in_base(self):
        r = grade_gate.read_in_base
        self.assertEqual(r("0x30", 16), 48)
        self.assertEqual(r("30", 16), 48)
        self.assertEqual(r("0X1F", 16), 31)
        self.assertEqual(r("48", 10), 48)
        self.assertIsNone(r("0x30", 10))
        self.assertIsNone(r("1g", 16))
        self.assertEqual(grade_gate.read_reference("0x30"), 48)
        self.assertEqual(grade_gate.read_reference("48"), 48)

    def test_gold_families(self):
        world = grade_gate.validate_world(load_world())
        pairs = {p["id"]: p for p in world["pairs"]}
        self.assertEqual([grade_gate.gold_valid(pairs["p1_sign_flip"], s) for s in (0, 1)], [True, False])
        self.assertEqual([grade_gate.gold_valid(pairs["p2_residue_both"], s) for s in (0, 1)], [True, False])
        self.assertEqual([grade_gate.gold_valid(pairs["p4_one_side"], s) for s in (0, 1)], [False, True])
        self.assertEqual([grade_gate.gold_valid(pairs["p6_base_both"], s) for s in (0, 1)], [False, True])
        self.assertEqual([grade_gate.gold_valid(pairs["p7_hex_flip"], s) for s in (0, 1)], [True, False])

    def test_least_residue_negative_reference(self):
        pair = {"family": "residue", "reference": "-4", "candidate": "3",
                "wordings": [{"requirement": {"modulus": 7, "least": True}, "score": 1}]}
        self.assertTrue(grade_gate.gold_valid(pair, 0))


class Strict(unittest.TestCase):
    def assertDeny(self, code, fn, *args):
        try:
            fn(*args)
        except grade_gate.Deny as exc:
            self.assertEqual(exc.code, code)
            return
        except EqCalled:
            self.fail("a value was compared before its type was checked")
        self.fail("no DENY")

    def world(self):
        return copy.deepcopy(load_world())

    def test_bad_scores(self):
        for value, code in ((True, "bad_type"), (False, "bad_type"), (IntSub(1), "bad_type"),
                            (FloatSub(1.0), "bad_type"), ("1", "bad_type"), (StrSub("1"), "bad_type"),
                            (None, "bad_type"), (float("nan"), "non_finite"), (float("inf"), "non_finite"),
                            (float("-inf"), "non_finite"), (RaisingEq("1"), "bad_type")):
            with self.subTest(value=repr(value)):
                w = self.world()
                w["pairs"][0]["wordings"][0]["score"] = value
                self.assertDeny(code, grade_gate.validate_world, w)

    def test_bad_threshold(self):
        for value, code in ((False, "bad_type"), (IntSub(0), "bad_type"), (float("nan"), "non_finite"),
                            (RaisingEq("0"), "bad_type"), (1, "threshold")):
            with self.subTest(value=repr(value)):
                w = self.world()
                w["threshold"] = value
                self.assertDeny(code, grade_gate.validate_world, w)

    def test_bad_strings(self):
        for field in ("id", "reference", "candidate", "family"):
            for value in (StrSub("3"), RaisingEq("3"), 3, True):
                with self.subTest(field=field, value=repr(value)):
                    w = self.world()
                    w["pairs"][0][field] = value
                    self.assertDeny("bad_type", grade_gate.validate_world, w)

    def test_bad_requirement_values(self):
        for value in (1, 0, IntSub(1), RaisingEq("x"), None):
            with self.subTest(value=repr(value)):
                w = self.world()
                w["pairs"][0]["wordings"][0]["requirement"]["positive_only"] = value
                self.assertDeny("bad_type", grade_gate.validate_world, w)
        for value in (True, IntSub(7), 7.0, RaisingEq("7")):
            with self.subTest(modulus=repr(value)):
                w = self.world()
                w["pairs"][1]["wordings"][0]["requirement"]["modulus"] = value
                self.assertDeny("bad_type", grade_gate.validate_world, w)
        for value in (True, IntSub(16), 16.0):
            with self.subTest(base=repr(value)):
                w = self.world()
                w["audits"][0]["base"] = value
                self.assertDeny("bad_type", grade_gate.validate_world, w)

    def test_raising_key_is_not_compared(self):
        w = self.world()
        pair = w["pairs"][0]
        pair[RaisingEq("note")] = 1
        self.assertDeny("bad_type", grade_gate.validate_world, w)
        w = self.world()
        w[StrSub("extra")] = 1
        self.assertDeny("bad_type", grade_gate.validate_world, w)

    def test_bad_declared(self):
        for value in (StrSub("PASS"), RaisingEq("PASS"), True, "pass"):
            with self.subTest(value=repr(value)):
                d = {"rows": [{"id": "p1_sign_flip", "arm_a": value, "arm_b": "FAIL",
                               "reason_b": "wrong_on_invalid_side"}]}
                code = "bad_verdict" if type(value) is str else "bad_type"
                self.assertDeny(code, grade_gate.validate_declared, d)

    def test_timeout_on_expiry(self):
        self.assertEqual(grade_gate.check_timeout({"seconds": 300, "on_expiry": "DENY"})["on_expiry"], "DENY")
        for value in ("HOLD", "PASS", "deny", "", StrSub("DENY"), RaisingEq("DENY"), None):
            with self.subTest(value=repr(value)):
                code = "on_expiry" if type(value) is str else "bad_type"
                self.assertDeny(code, grade_gate.check_timeout, {"seconds": 300, "on_expiry": value})
        for value in (True, 0, -1, 300.0, IntSub(300)):
            with self.subTest(seconds=repr(value)):
                code = "out_of_range" if type(value) is int else "bad_type"
                self.assertDeny(code, grade_gate.check_timeout, {"seconds": value, "on_expiry": "DENY"})

    def test_module_timeout_is_checked_by_run(self):
        saved = dict(grade_gate.TIMEOUT)
        try:
            grade_gate.TIMEOUT["on_expiry"] = "HOLD"
            rc, out, err = run_main(VALID)
            self.assertEqual((rc, out), (2, ""))
            self.assertTrue(err.startswith("DENY on_expiry: "))
        finally:
            grade_gate.TIMEOUT.clear()
            grade_gate.TIMEOUT.update(saved)

    def test_caps(self):
        w = self.world()
        base = w["pairs"][0]
        w["pairs"] = []
        for i in range(64):
            p = copy.deepcopy(base)
            p["id"] = "m%02d" % i
            w["pairs"].append(p)
        self.assertEqual(len(grade_gate.validate_world(w)["pairs"]), 64)
        p = copy.deepcopy(base)
        p["id"] = "m64"
        w["pairs"].append(p)
        self.assertDeny("too_many", grade_gate.validate_world, w)

    def test_depth_cap(self):
        ok = b"[" * 8 + b"]" * 8
        self.assertEqual(grade_gate.parse_json_bytes(ok, "x"), [[[[[[[[]]]]]]]])
        self.assertDeny("too_deep", grade_gate.parse_json_bytes, b"[" * 9 + b"]" * 9, "x")

    def test_flip_rules(self):
        w = self.world()
        w["pairs"][0]["candidate"] = "3"
        self.assertDeny("not_a_flip", grade_gate.validate_world, w)
        w = self.world()
        w["pairs"][0]["wordings"][1]["requirement"]["positive_only"] = False
        self.assertDeny("same_requirement", grade_gate.validate_world, w)
        w = self.world()
        w["audits"][1]["id"] = "a1_hex_48"
        self.assertDeny("duplicate_id", grade_gate.validate_world, w)


class Files(unittest.TestCase):
    def test_valid_case_matches_declared(self):
        rc, out, err = run_main(VALID)
        self.assertEqual((rc, err), (0, ""))
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(out, fh.read())
        self.assertIn("declared table: match\n", out)

    def test_every_bad_fixture_is_deny_exit_2(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        names = sorted(n for n in os.listdir(os.path.join(FIX, "bad")) if n != "EXPECTED.json")
        self.assertEqual(names, sorted(expected))
        self.assertEqual(len(names), 53)
        for name in names:
            with self.subTest(name=name):
                rc, out, err = run_main(os.path.join(FIX, "bad", name))
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertEqual(err.count("\n"), 1)
                self.assertTrue(err.startswith("DENY %s: " % expected[name]), err)

    def test_every_mismatch_fixture_exits_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), 9)
        for name in names:
            with self.subTest(name=name):
                rc, out, err = run_main(os.path.join(FIX, "mismatch", name))
                self.assertEqual((rc, err), (1, ""))
                self.assertIn("declared table: MISMATCH\n", out)

    def test_row_swap_with_equal_counts_fails(self):
        obs = grade_gate.observe(grade_gate.validate_world(load_world()))
        swapped = list(obs)
        swapped[1] = (obs[1][0],) + obs[2][1:]
        swapped[2] = (obs[2][0],) + obs[1][1:]
        self.assertEqual(sorted(r[1:] for r in swapped), sorted(r[1:] for r in obs))
        self.assertEqual(len(grade_gate.compare_tables(obs, swapped)), 2)
        self.assertEqual(grade_gate.compare_tables(obs, list(obs)), [])
        self.assertEqual(len(grade_gate.compare_tables(obs, obs[:-1])), 1)

    def test_pin_hash_checked_even_when_size_matches(self):
        rc, out, err = run_main(os.path.join(FIX, "bad", "pin_mismatch"))
        self.assertEqual((rc, out), (2, ""))
        with open(os.path.join(FIX, "bad", "pin_mismatch", "world.json"), "rb") as fh:
            size = len(fh.read())
        with open(os.path.join(FIX, "bad", "pin_mismatch", "pins.txt"), encoding="utf-8") as fh:
            self.assertIn("  %d  world.json" % size, fh.read())

    def test_cli_subprocess(self):
        ok = subprocess.run([sys.executable, "-B", "grade_gate.py", "--case", VALID], cwd=HERE,
                            capture_output=True, text=True, timeout=60)
        self.assertEqual(ok.returncode, 0)
        bad = subprocess.run([sys.executable, "-B", "grade_gate.py", "--case",
                              os.path.join(FIX, "bad", "nan_literal")], cwd=HERE,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual((bad.returncode, bad.stdout), (2, ""))
        self.assertEqual(bad.stderr, "DENY non_finite: world.json contains NaN\n")
        usage = subprocess.run([sys.executable, "-B", "grade_gate.py"], cwd=HERE,
                               capture_output=True, text=True, timeout=60)
        self.assertEqual((usage.returncode, usage.stdout), (2, ""))

    def test_demo_twice_is_byte_identical(self):
        outs = [subprocess.run([sys.executable, "-B", "demo.py"], cwd=HERE, capture_output=True,
                               timeout=60).stdout for _ in range(2)]
        self.assertEqual(outs[0], outs[1])
        with open(os.path.join(HERE, "verdicts.md"), "rb") as fh:
            self.assertEqual(outs[0], fh.read())


def random_pair(rng, i):
    fam = rng.choice(("sign", "residue", "base"))
    if fam == "sign":
        r = rng.randint(-6, 6)
        c = rng.choice((r, -r, r + 1, -r - 1))
        reqs = [{"positive_only": False}, {"positive_only": True}]
        ref, cand = str(r), str(c)
    elif fam == "residue":
        m = rng.randint(2, 9)
        r = rng.randint(-12, 12)
        c = r + m * rng.randint(-2, 2) + rng.choice((0, 0, 0, 1))
        reqs = [{"modulus": m, "least": False}, {"modulus": m, "least": True}]
        ref, cand = str(r), str(c)
    else:
        v = rng.randint(0, 300)
        ref = rng.choice(("0x%x" % v, str(v)))
        cand = rng.choice((str(v), "%x" % v, "0x%x" % v, "0X%X" % v, "0" + str(v), str(v + 48)))
        reqs = [{"base": 10}, {"base": 16}]
    if rng.random() < 0.5:
        reqs.reverse()
    return {"id": "r%04d" % i, "family": fam, "reference": ref, "candidate": cand,
            "wordings": [{"requirement": q, "score": rng.choice(SCORES)} for q in reqs]}


def random_audit(rng, i):
    v = rng.randint(0, 300)
    base = rng.choice((10, 16))
    ref = rng.choice(("0x%x" % v, str(v)))
    w = rng.choice((v, v + 48, v + 1))
    cand = rng.choice(("0x%x" % w, "%x" % w, str(w), "0" + str(w)))
    return {"id": "x%04d" % i, "base": base, "reference": ref, "candidate": cand,
            "grade": rng.choice(("accept", "reject"))}


def loads(pair):
    try:
        grade_gate.check_pair(pair, "p")
    except grade_gate.Deny:
        return False
    return True


class OracleAgreement(unittest.TestCase):
    def test_plants(self):
        world = grade_gate.validate_world(load_world())
        for pair in world["pairs"]:
            self.assertEqual(oracle.pair_b(pair), grade_gate.arm_b_pair(pair)[0], pair["id"])
        for item in world["audits"]:
            self.assertEqual(oracle.audit_b(item), grade_gate.arm_b_audit(item)[0], item["id"])

    def test_seeded_random(self):
        rng = random.Random(SEED)
        checked = 0
        for i in range(600):
            pair = random_pair(rng, i)
            if loads(pair):
                checked += 1
                self.assertEqual(oracle.pair_b(pair), grade_gate.arm_b_pair(pair)[0], pair)
            item = random_audit(rng, i)
            grade_gate.check_audit(item, "a")
            self.assertEqual(oracle.audit_b(item), grade_gate.arm_b_audit(item)[0], item)
        self.assertGreater(checked, 250)

    def test_exhaustive_small_sign_and_residue(self):
        checked = 0
        for r, c, s0, s1 in itertools.product(range(-3, 4), range(-3, 4), (-1, 0, 1), (-1, 0, 1)):
            for fam, reqs in (("sign", [{"positive_only": False}, {"positive_only": True}]),
                              ("residue", [{"modulus": 3, "least": False}, {"modulus": 3, "least": True}])):
                pair = {"id": "e", "family": fam, "reference": str(r), "candidate": str(c),
                        "wordings": [{"requirement": reqs[0], "score": s0},
                                     {"requirement": reqs[1], "score": s1}]}
                if loads(pair):
                    checked += 1
                    self.assertEqual(oracle.pair_b(pair), grade_gate.arm_b_pair(pair)[0], pair)
        self.assertGreater(checked, 100)


class RunnerRules(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_crash_is_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}', False, "m"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_probe_is_required(self):
        self.assertEqual(mutants.classify(1, '{"failures": 3, "errors": 0}', False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, 'PROBE_LOADED other\n{"failures": 3, "errors": 0}', False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, 'PROBE_LOADED m\n{"failures": 3, "errors": 0}', False, "m"),
                         "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}', False, "m"), "SURVIVED")

    def test_required_names(self):
        names = [m[0] for m in mutants.MUTANTS]
        for want in ("higher_score_counts_as_pass_in_b", "one_side_only_in_b", "base_check_dropped",
                     "threshold_flip", "type_check_dropped", "expiry_not_deny"):
            self.assertIn(want, mutants.REQUIRED)
            self.assertIn(want, names)


if __name__ == "__main__":
    unittest.main()
