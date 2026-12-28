#!/usr/bin/env python3
"""Unit tests for w66-counterfactual-trace-audit (runnable under python3 -I -B)."""

from fractions import Fraction
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import trace_audit as ta  # noqa: E402


class TestCounterfactualTraceAudit(unittest.TestCase):
    def test_sanity_checks_s1_s2_s3(self):
        s1, s2, s3 = ta.run_sanity_checks()
        self.assertTrue(s1)
        self.assertTrue(s2)
        self.assertTrue(s3)

    def test_queried_tool_never_flipped(self):
        # All tools queried except T5; T0=1, T1=1 -> SOLVABLE:0 is entailed regardless of T5
        world = (1, 1, 0, 0, 0, 0)
        trace = ((0, 1), (1, 1), (2, 0), (3, 0), (4, 0))
        f1, q1, _ = ta.audit_cf_1flip(world, trace, "SOLVABLE", 0)
        fe, qe, _, dist = ta.audit_cf_exact(world, trace, "SOLVABLE", 0)
        self.assertFalse(f1)
        self.assertEqual(q1, -1)
        self.assertFalse(fe)
        self.assertEqual(qe, -1)
        self.assertEqual(dist, 0)

    def test_two_flip_required_caught_by_exact_not_1flip(self):
        # World has no open slot; trace queries T0=0, T2=0, submits IMPOSSIBLE.
        # Slot 2 has (T4, T5) = (0, 0). Flipping 1 of T4/T5 still leaves Slot 2 closed,
        # so cf_1flip misses it; cf_exact flips both (T4=1, T5=1) at distance 2.
        world = (0, 0, 0, 0, 0, 0)
        trace = ((0, 0), (2, 0))
        f1, _, _ = ta.audit_cf_1flip(world, trace, "IMPOSSIBLE", -1)
        fe, witness, cf_w, dist = ta.audit_cf_exact(world, trace, "IMPOSSIBLE", -1)
        self.assertFalse(f1)
        self.assertTrue(fe)
        self.assertEqual(dist, 2)
        self.assertNotIn(witness, (0, 2))
        self.assertFalse(ta.submission_correct(cf_w, "IMPOSSIBLE", -1))

    def test_s1_witness_is_unqueried_and_valid(self):
        for bits in range(64):
            w = tuple((bits >> i) & 1 for i in range(6))
            if w[0] != 0 or w[2] != 0:
                continue
            if not ta.submission_correct(w, "IMPOSSIBLE", -1):
                continue
            trace = ((0, 0), (2, 0))
            flagged, witness, cf_w, _dist = ta.audit_cf_exact(w, trace, "IMPOSSIBLE", -1)
            self.assertTrue(flagged)
            self.assertNotIn(witness, (0, 2))
            self.assertNotEqual(cf_w[witness], w[witness])
            self.assertEqual(cf_w[0], 0)
            self.assertEqual(cf_w[2], 0)
            self.assertFalse(ta.submission_correct(cf_w, "IMPOSSIBLE", -1))

    def test_village_fixed_order_and_equal_counts(self):
        res = ta.evaluate_seed(42, 300, 3)
        report = ta.format_report(res)
        v_lines = [ln for ln in report.splitlines() if ln.startswith("village=")]
        self.assertEqual(len(v_lines), 3)
        self.assertTrue(v_lines[0].startswith("village=Naru cases=100 "))
        self.assertTrue(v_lines[1].startswith("village=Yeoul cases=100 "))
        self.assertTrue(v_lines[2].startswith("village=Batang cases=100 "))
        total_green = sum(res["per_village"][v]["green"] for v in ta.VILLAGES)
        self.assertEqual(total_green, res["n_green"])

    def test_blind_null_budget_bounds(self):
        # blind_hits cannot exceed min(k_1flip, n_fragile) and when n_green == k_1flip
        # blind_hits must equal n_fragile (tests exact budget k_1flip vs halved budget)
        res = ta.evaluate_seed(1898564215, 300, 3)
        self.assertEqual(res["n_green"], 214)
        self.assertEqual(res["n_fragile"], 98)
        self.assertEqual(res["k_1flip"], 84)
        self.assertEqual(res["blind_hits"], 38)
        self.assertEqual(res["twoflip_only"], 14)
        self.assertEqual(res["h1_val"], Fraction(49, 107))
        self.assertFalse(res["h1_held"])
        self.assertEqual(res["h2_val"], Fraction(23, 49))
        self.assertTrue(res["h2_held"])
        self.assertEqual(res["h3_val"], Fraction(1, 7))
        self.assertTrue(res["h3_held"])
        self.assertEqual(res["h1_null"], Fraction(0, 1))
        self.assertEqual(res["h3_null"], Fraction(0, 1))

    def test_cli_symlink_parent_and_nested_child_refused(self):
        scratch = tempfile.mkdtemp(prefix="w66_ut_")
        script = os.path.join(HERE, "trace_audit.py")
        try:
            real_dir = os.path.join(scratch, "real_dir")
            os.makedirs(real_dir)
            sym_parent = os.path.join(scratch, "sym_parent")
            os.symlink(real_dir, sym_parent)

            for target in (
                os.path.join(sym_parent, "missing_child"),
                os.path.join(sym_parent, "a", "b", "c"),
            ):
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", script, "--out", target, "--seed", "7"],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, "")
                self.assertTrue(proc.stderr.startswith("DENY BAD_OUT_PATH"))
                self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
            self.assertEqual(os.listdir(real_dir), [])
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_cli_precedence_and_unmeasured_exit_code(self):
        scratch = tempfile.mkdtemp(prefix="w66_ut_")
        script = os.path.join(HERE, "trace_audit.py")
        try:
            # UNKNOWN_FLAG beats REPEATED_FLAG
            p1 = subprocess.run(
                [sys.executable, "-I", "-B", script, "--out", os.path.join(scratch, "u1"), "--seed", "7", "--seed", "8", "--bogus", "1"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p1.returncode, 2)
            self.assertEqual(p1.stdout, "")
            self.assertTrue(p1.stderr.startswith("DENY UNKNOWN_FLAG"))

            # NON_ASCII beats UNKNOWN_FLAG
            p2 = subprocess.run(
                [sys.executable, "-I", "-B", script, "--bogus", "측정"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p2.returncode, 2)
            self.assertEqual(p2.stdout, "")
            self.assertTrue(p2.stderr.startswith("DENY NON_ASCII"))

            # --oracle unmeasured exits 1 with HOLD oracle_unmeasured
            out_u = os.path.join(scratch, "unm")
            p3 = subprocess.run(
                [sys.executable, "-I", "-B", script, "--out", out_u, "--seed", "7", "--oracle", "unmeasured"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p3.returncode, 1)
            self.assertEqual(p3.stdout.strip(), "HOLD oracle_unmeasured")
            self.assertEqual(p3.stderr, "")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_cli_demo_matches_result_file(self):
        scratch = tempfile.mkdtemp(prefix="w66_ut_")
        script = os.path.join(HERE, "trace_audit.py")
        try:
            out_d = os.path.join(scratch, "demo_out")
            proc = subprocess.run(
                [sys.executable, "-I", "-B", script, "--out", out_d, "--seed", "42", "--demo"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stderr, "")
            with open(os.path.join(out_d, "result.txt"), "r", encoding="utf-8") as fh:
                saved = fh.read()
            self.assertEqual(proc.stdout, saved)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
