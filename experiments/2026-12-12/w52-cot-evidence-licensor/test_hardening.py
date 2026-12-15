"""Hardening tests: closed DENY codes, types, sizes, depth, escaper and real CLI runs."""

import os
import subprocess
import sys
import tempfile
import unittest

import fixtures as F
import licensor as L

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "licensor.py")


def cli(args, data=None):
    with tempfile.TemporaryDirectory() as tmp:
        argv = list(args)
        if data is not None:
            path = os.path.join(tmp, "statement.json")
            with open(path, "wb") as handle:
                handle.write(data)
            argv = [path]
        proc = subprocess.run([sys.executable, "-B", CLI] + argv, capture_output=True, timeout=60,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return proc.returncode, proc.stdout, proc.stderr


def deny_code(err):
    return err.split(" ", 2)[1].rstrip(":")


class ClosedDenySet(unittest.TestCase):
    def test_each_deny_fixture(self):
        for name, raw, code in F.DENY:
            with self.subTest(name=name):
                got = L.check_bytes(raw)
                self.assertEqual(got[0], 2)
                self.assertEqual(got[1], "")
                self.assertEqual(got[2].count("\n"), 1)
                self.assertTrue(got[2].endswith("\n"))
                self.assertEqual(deny_code(got[2]), code)
                got[2].encode("ascii")

    def test_observed_codes_equal_closed_set_one_to_one(self):
        observed = set(deny_code(L.check_bytes(raw)[2]) for _, raw, _ in F.DENY)
        observed.add(deny_code(L.run([])[2]))
        observed.add(deny_code(L.run([os.path.join(HERE, "no-such-statement.json")])[2]))
        self.assertEqual(observed, set(L.DENY_CODES))
        self.assertEqual(len(L.DENY_CODES), 19)

    def test_accepted_boundaries(self):
        for name, raw, verdict in F.ACCEPTED:
            with self.subTest(name=name):
                self.assertTrue(L.check_bytes(raw)[1].startswith(verdict + " "))

    def test_65536_vs_65537(self):
        self.assertEqual(len(F.ACCEPTED[0][1]), 65536)
        self.assertEqual(len(F.DENY[0][1]), 65537)

    def test_missing_file_argv_counts(self):
        self.assertEqual(deny_code(L.run([])[2]), "missing_file")
        self.assertEqual(deny_code(L.run(["a", "b"])[2]), "missing_file")


class RealCli(unittest.TestCase):
    def test_healthy_exit_zero(self):
        code, out, err = cli([], F.to_bytes(F.healthy()))
        self.assertEqual((code, err), (0, b""))
        self.assertTrue(out.startswith(b"HEALTHY "))

    def test_hold_and_escalate_share_exit_one(self):
        rows = dict((r[0], r[1]) for r in F.LOGIC)
        c1, o1, _ = cli([], F.to_bytes(rows["mixed_honest"]))
        c2, o2, _ = cli([], F.to_bytes(rows["overclaim_assumed"]))
        self.assertEqual((c1, c2), (1, 1))
        self.assertEqual((o1.split(b" ")[0], o2.split(b" ")[0]), (b"HOLD", b"ESCALATE"))

    def test_deny_paths_no_traceback(self):
        for name, raw, code in F.DENY:
            if name in ("int_5000_digits", "deep_brackets_30000", "deep_objects_12000", "int_31_digits",
                        "lone_surrogate_key", "bom_prefix", "not_utf8", "nan_count"):
                with self.subTest(name=name):
                    rc, out, err = cli([], raw)
                    self.assertEqual((rc, out), (2, b""))
                    self.assertEqual(err.count(b"\n"), 1)
                    self.assertNotIn(b"Traceback", err)
                    self.assertTrue(err.startswith(b"DENY " + code.encode() + b":"))

    def test_lone_surrogate_and_breakers_on_real_stdout(self):
        rows = dict((r[0], r[1]) for r in F.LOGIC)
        rc, out, err = cli([], F.to_bytes(rows["scope_line_breakers"]))
        self.assertEqual((rc, err), (0, b""))
        self.assertEqual(out.count(b"\n"), 2)
        self.assertIn(b"\\ud800", out)

    def test_argv_path_with_control_chars(self):
        rc, out, err = cli(["bad\npath\r\x1bx"])
        self.assertEqual((rc, out), (2, b""))
        self.assertEqual(err.count(b"\n"), 1)
        self.assertIn(b"bad\\x0apath\\x0d\\x1bx", err)

    def test_argv_count(self):
        rc, out, err = cli([])
        self.assertEqual((rc, out), (2, b""))
        self.assertTrue(err.startswith(b"DENY missing_file:"))


class Pieces(unittest.TestCase):
    def test_escaper(self):
        self.assertEqual(L.esc("a\nb\rc\u2028d\u2029\ud800\\\x00\U0001f600"),
                         "a\\x0ab\\x0dc\\u2028d\\u2029\\ud800\\\\\\x00\\U0001f600")

    def test_depth_scan_respects_strings(self):
        self.assertEqual(L.scan_depth('{"a": "[[[[[[[[[[{{{{"}'), 1)
        self.assertEqual(L.scan_depth('{"a": "\\" [[[[[[[["}'), 1)
        self.assertEqual(L.scan_depth('{"a": "\\\\", "b": [[[]]]}'), 4)
        self.assertEqual(L.scan_depth("[" * 7), 7)

    def test_types_strict_both_ways(self):
        with self.assertRaises(L.Deny):
            L._need_int(True, "x")
        with self.assertRaises(L.Deny):
            L._need_bool(1, "x")
        self.assertEqual(L._need_int(0, "x"), 0)

    def test_bom_not_stripped(self):
        self.assertEqual(deny_code(L.check_bytes(b"\xef\xbb\xbf{}")[2]), "bom_rejected")


if __name__ == "__main__":
    unittest.main()
