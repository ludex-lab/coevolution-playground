"""Tests for precision_gate, oracle and the mutant runner. Stdlib unittest only."""

import io
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import mutants
import oracle
import precision_gate

gate = precision_gate

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
with open(os.path.join(HERE, "verdicts.md"), "rb") as _fh:
    VERDICTS = _fh.read().decode("ascii")

PLANTS = [
    ("p1_mul_extra_digits", "PASS", "numerically_correct", "FAIL", "false_precision"),
    ("p2_mul_justified", "PASS", "numerically_correct", "PASS", "justified"),
    ("p3_add_extra_digit", "PASS", "numerically_correct", "FAIL", "false_precision"),
    ("p4_add_uses_places", "PASS", "numerically_correct", "PASS", "justified"),
    ("p5_div_extra_digits", "PASS", "numerically_correct", "FAIL", "false_precision"),
    ("p6_exact_count", "PASS", "numerically_correct", "PASS", "justified"),
    ("p7_tie_half_up", "PASS", "numerically_correct", "PASS", "justified"),
    ("p8_wrong_value", "FAIL", "wrong_value", "FAIL", "wrong_value"),
    ("p9_trailing_zeros", "PASS", "numerically_correct", "ESCALATE", "ambiguous_trailing_zeros"),
]
ITEM5_BAD = ("json_number", "bool_value", "nan_token", "infinity_token", "leading_plus", "bom", "cr",
             "non_ascii_digit", "unknown_op")
GRID_SIZE = 44116


def run_main(argv):
    """In-process gate run -> (rc, stdout, stderr). An escaped exception is reported as rc 'raised'."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = gate.main(argv)
    except (TypeError, ValueError, KeyError, IndexError, AttributeError, ArithmeticError, RuntimeError) as exc:
        return "raised:" + type(exc).__name__, out.getvalue(), err.getvalue()
    return rc, out.getvalue(), err.getvalue()


def mk(op, a, b, reported, a_exact=False, b_exact=False):
    return gate.check_case({"id": "t", "op": op, "a": a, "b": b, "reported": reported,
                            "a_exact": a_exact, "b_exact": b_exact}, "t")


def arms(*args, **kw):
    case = mk(*args, **kw)
    return gate.arm_a(case) + gate.arm_b(case)


class RaisingStr(str):
    def __eq__(self, other):
        raise RuntimeError("compared")

    def __hash__(self):
        raise RuntimeError("hashed")


class TestTable(unittest.TestCase):
    def test_valid_table_equals_verdicts_md_and_exits_0(self):
        rc, out, err = run_main([])
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(out, VERDICTS)

    def test_case_flag_gives_same_table(self):
        self.assertEqual(run_main(["--case", VALID]), (0, VERDICTS, ""))

    def test_plants_in_order(self):
        cases, declared = gate.load_case_dir(VALID)
        self.assertEqual(gate.observe(cases), PLANTS)
        self.assertEqual(declared, PLANTS)

    def test_tallies_line(self):
        self.assertIn("cases 9 | arm A PASS 8 FAIL 1 | arm B PASS 4 FAIL 4 ESCALATE 1 | "
                      "A PASS but B not PASS 4 | mismatches 0\n", VERDICTS)

    def test_demo_byte_identical_twice(self):
        runs = [subprocess.run([sys.executable, "-B", "demo.py"], cwd=HERE, capture_output=True, timeout=60)
                for _ in range(2)]
        for proc in runs:
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, VERDICTS.encode("ascii"))
        self.assertEqual(runs[0].stdout, runs[1].stdout)

    def test_bad_args_deny(self):
        rc, out, _ = run_main(["--bogus"])
        self.assertEqual((rc, out), (2, ""))


class TestFixtures(unittest.TestCase):
    def test_item5_classes_present(self):
        names = set(os.listdir(os.path.join(FIX, "bad")))
        for name in ITEM5_BAD:
            self.assertIn(name, names)

    def test_every_bad_fixture_is_deny_exit_2(self):
        for name in sorted(os.listdir(os.path.join(FIX, "bad"))):
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(FIX, "bad", name)])
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertTrue(err.startswith("DENY bad_input: "))
                self.assertEqual(err.count("\n"), 1)

    def test_every_mismatch_fixture_exits_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), 8)
        for name in names:
            with self.subTest(name=name):
                rc, out, _ = run_main(["--case", os.path.join(FIX, "mismatch", name)])
                self.assertEqual(rc, 1)
                self.assertNotIn("mismatches 0\n", out)

    def test_compare_is_row_by_row_in_order(self):
        swapped = [PLANTS[1], PLANTS[0]] + PLANTS[2:]
        self.assertEqual(len(gate.compare(PLANTS, swapped)), 2)
        self.assertEqual(gate.compare(PLANTS, PLANTS), [])
        self.assertEqual(len(gate.compare(PLANTS, PLANTS[:-1])), 1)


class TestRules(unittest.TestCase):
    def test_sig_figs(self):
        for text, want in (("0.0030", 2), ("-0.050", 2), ("0.3", 1), ("100.0", 4), ("1.20e3", 3),
                           ("1.2e3", 2), ("55.35", 4), ("1200", 4), ("7", 1)):
            with self.subTest(text=text):
                self.assertEqual(gate.sig_figs(text), want)

    def test_decimal_places(self):
        for text, want in (("12.41", 2), ("55", 0), ("1.2e3", -2), ("1.20e-3", 5), ("1200", 0)):
            with self.subTest(text=text):
                self.assertEqual(gate.decimal_places(text), want)

    def test_ambiguity(self):
        for text, want in (("1200", True), ("10", True), ("-40", True), ("1.2e3", False), ("1.20e3", False),
                           ("120.0", False), ("7", False), ("1201", False), ("0.30", False)):
            with self.subTest(text=text):
                self.assertEqual(gate.is_ambiguous(text), want)

    def test_mul_uses_sf_not_dp(self):
        self.assertEqual(arms("mul", "123.4", "0.05", "6.2"), ("PASS", "numerically_correct", "FAIL", "false_precision"))
        self.assertEqual(arms("mul", "123.4", "0.05", "6"), ("PASS", "numerically_correct", "PASS", "justified"))

    def test_add_uses_dp_not_sf(self):
        self.assertEqual(arms("add", "1200.5", "0.3", "1200.8"), ("PASS", "numerically_correct", "PASS", "justified"))
        self.assertEqual(arms("sub", "5.25", "0.1", "5.15"), ("PASS", "numerically_correct", "FAIL", "false_precision"))

    def test_leading_zeros_do_not_count(self):
        self.assertEqual(arms("mul", "0.0030", "2.0", "0.0060"), ("PASS", "numerically_correct", "PASS", "justified"))

    def test_exact_inputs(self):
        self.assertEqual(arms("mul", "2", "3.14", "6.28", a_exact=True)[2:], ("PASS", "justified"))
        self.assertEqual(arms("mul", "2", "3.14", "6.28")[2:], ("FAIL", "false_precision"))
        self.assertEqual(arms("div", "1", "3", "0.333333", a_exact=True, b_exact=True)[2:], ("PASS", "justified"))

    def test_ties_round_up_away_from_zero(self):
        self.assertTrue(gate.TIE_ROUNDS_UP is True)
        self.assertEqual(arms("mul", "2.5", "1.3", "3.3")[:2], ("PASS", "numerically_correct"))
        self.assertEqual(arms("mul", "2.5", "1.3", "3.2")[:2], ("FAIL", "wrong_value"))
        self.assertEqual(arms("mul", "-2.5", "1.3", "-3.3")[:2], ("PASS", "numerically_correct"))
        self.assertEqual(arms("div", "1.0", "8.0", "0.13")[:2], ("PASS", "numerically_correct"))
        self.assertEqual(arms("div", "1.0", "8.0", "0.12")[:2], ("FAIL", "wrong_value"))
        self.assertEqual(arms("div", "-1.0", "8.0", "-0.13")[:2], ("PASS", "numerically_correct"))

    def test_ambiguous_input_escalates(self):
        self.assertEqual(arms("mul", "40", "1.5", "6.0e1")[2:],
                         ("ESCALATE", "ambiguous_trailing_zeros"))

    def test_fewer_digits_is_justified(self):
        self.assertEqual(arms("mul", "12.3", "4.56", "6e1"), ("PASS", "numerically_correct", "PASS", "justified"))


class TestTypes(unittest.TestCase):
    def assert_deny(self, fn, *args):
        try:
            fn(*args)
        except gate.Deny:
            return
        except (TypeError, ValueError, KeyError, AttributeError, RuntimeError) as exc:
            self.fail("raised %s instead of DENY" % type(exc).__name__)
        self.fail("no DENY")

    def test_number_text_exact_str_only(self):
        for value in (True, False, 12, 12.3, float("nan"), float("inf"), None, ["1"], RaisingStr("12.3")):
            with self.subTest(value=type(value).__name__):
                self.assert_deny(gate.check_number_text, value, "x")

    def test_raising_eq_op_is_refused_not_compared(self):
        self.assert_deny(gate.check_case, {"id": "t", "op": RaisingStr("mul"), "a": "1.0", "b": "2.0",
                                           "reported": "2.0"}, "t")

    def test_exact_flag_is_exact_bool(self):
        for value in (1, 0, "true", None):
            with self.subTest(value=value):
                self.assert_deny(lambda: mk("mul", "2", "3.14", "6.28", a_exact=value))

    def test_unicode_digits_refused(self):
        for text in ("5\u0665", "\uff15\uff15", "\u00b2"):
            with self.subTest(text=text):
                self.assert_deny(gate.check_number_text, text, "x")


class TestTimeout(unittest.TestCase):
    def test_declared_timeout(self):
        self.assertEqual(gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertIs(gate.check_timeout(gate.TIMEOUT), gate.TIMEOUT)

    def test_other_on_expiry_is_refused(self):
        for value in ("HOLD", "PASS", "deny", "", None, "ESCALATE"):
            with self.subTest(value=value):
                with self.assertRaises(gate.Deny):
                    gate.check_timeout({"seconds": 300, "on_expiry": value})


class TestOracle(unittest.TestCase):
    def test_oracle_agrees_on_plants(self):
        cases, _ = gate.load_case_dir(VALID)
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertEqual(oracle.arm_b(case), gate.arm_b(case))

    def test_oracle_agrees_on_exhaustive_grid(self):
        cases = oracle.grid()
        self.assertEqual(len(cases), GRID_SIZE)
        bad = [c["id"] for c in cases if oracle.arm_b(c) != gate.arm_b(gate.check_case(c, c["id"]))]
        self.assertEqual(bad, [])


class TestMutantRunner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")

    def test_crash_is_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")
        self.assertEqual(mutants.classify(0, '{"failures": 3, "errors": 0}\n', False, "m"), "CRASH")

    def test_failure_is_a_kill(self):
        self.assertEqual(mutants.classify(1, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m"),
                         "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"),
                         "SURVIVED")


if __name__ == "__main__":
    unittest.main()
