import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reliability_floor as gate  # noqa: E402

FDIR = os.path.join(HERE, "fixtures")


def fixture_dirs():
    out = []
    for name in sorted(os.listdir(FDIR)):
        p = os.path.join(FDIR, name)
        if name == "deny":
            out += [os.path.join(p, d) for d in sorted(os.listdir(p))]
        elif os.path.isdir(p):
            out.append(p)
    return out


class FixtureGolden(unittest.TestCase):
    def test_every_fixture_matches_expected(self):
        dirs = fixture_dirs()
        self.assertGreaterEqual(len(dirs), 80)
        for d in dirs:
            code, out, err = gate.main(["reliability_floor.py", os.path.join(d, "case.json")])
            got = ("exit=%d\n" % code) + (out if code != 2 else err)
            with open(os.path.join(d, "expected.txt"), encoding="utf-8") as fh:
                self.assertEqual(got, fh.read(), d)
            if code == 2:
                self.assertEqual(out, "")
                self.assertEqual(err.count("\n"), 1)
            else:
                self.assertEqual(err, "")
                self.assertTrue(out.rstrip("\n").split("\n")[-1].startswith("verdict "))

    def test_index_lists_every_fixture(self):
        with open(os.path.join(FDIR, "INDEX.tsv"), encoding="utf-8") as fh:
            rows = fh.read().splitlines()
        self.assertEqual(len(rows), len(fixture_dirs()))

    def test_named_verdicts(self):
        want = {"healthy_k1": "verdict HEALTHY", "stratified_far": "verdict HEALTHY",
                "inflated_k3": "verdict ESCALATE reported_rate_biased",
                "inverted_k1": "verdict ESCALATE inverted_gate", "inverted_k3": "verdict ESCALATE inverted_gate",
                "below_floor_k3": "verdict HOLD below_reliability_floor",
                "floor_hat_above": "verdict HOLD below_reliability_floor",
                "j_sign_unresolved": "verdict HOLD j_sign_unresolved",
                "gold_n1_zero": "verdict HOLD gold_class_empty", "gold_n0_zero": "verdict HOLD gold_class_empty",
                "k_mismatch_low": "verdict HOLD calibration_not_at_gate_K",
                "k_mismatch_high": "verdict HOLD calibration_not_at_gate_K",
                "unattested": "verdict HOLD calibration_unattested", "clipped_rg": "verdict HOLD clipped_estimate",
                "pos_min_minus": "verdict HOLD gold_too_small", "neg_min_minus": "verdict HOLD gold_too_small",
                "boundary_cap": "verdict HEALTHY"}
        for name, line in want.items():
            code, out, err = gate.main(["x", os.path.join(FDIR, name, "case.json")])
            self.assertEqual(out.rstrip("\n").split("\n")[-1], line, name)
        code, out, err = gate.main(["x", os.path.join(FDIR, "j_zero", "case.json")])
        self.assertIn("finding HOLD uninformative_gate", out)
        code, out, err = gate.main(["x", os.path.join(FDIR, "stratified_far", "case.json")])
        self.assertIn("gold_mean n/a", out)
        code, out, err = gate.main(["x", os.path.join(FDIR, "stratified_below_floor", "case.json")])
        self.assertIn("no_unbiased_fallback", out)
        code, out, err = gate.main(["x", os.path.join(FDIR, "slip_exact_tol", "case.json")])
        self.assertIn("exact=3/10 tol-|r-pi_hat| exact=0 point_within_tol=yes", out)
        self.assertNotIn("reported_rate_biased", out)
        for name in ("pos_min", "pos_min_plus", "neg_min", "neg_min_plus"):
            code, out, err = gate.main(["x", os.path.join(FDIR, name, "case.json")])
            self.assertNotIn("gold_too_small", out, name)


class ProcessLevel(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-B", os.path.join(HERE, "reliability_floor.py")] + list(args),
                              capture_output=True, env=env)

    def test_exit_codes(self):
        self.assertEqual(self.run_cli(os.path.join(FDIR, "healthy_k1", "case.json")).returncode, 0)
        self.assertEqual(self.run_cli(os.path.join(FDIR, "below_floor_k3", "case.json")).returncode, 1)
        self.assertEqual(self.run_cli(os.path.join(FDIR, "inverted_k1", "case.json")).returncode, 1)
        p = self.run_cli(os.path.join(FDIR, "deny", "deep_list", "case.json"))
        self.assertEqual((p.returncode, p.stdout, p.stderr.count(b"\n")), (2, b"", 1))
        self.assertTrue(p.stderr.startswith(b"DENY bad_json: "))
        p = self.run_cli()
        self.assertEqual((p.returncode, p.stdout, p.stderr.count(b"\n")), (2, b"", 1))

    def test_newline_path_is_one_line(self):
        d = tempfile.mkdtemp()
        try:
            p = self.run_cli(os.path.join(d, "no\nsuch\rfile.json"))
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, b"")
            self.assertEqual(p.stderr.count(b"\n"), 1)
            self.assertIn(b"\\x0a", p.stderr)
            self.assertTrue(p.stderr.startswith(b"DENY missing_file: "))
        finally:
            os.rmdir(d)


if __name__ == "__main__":
    unittest.main()
