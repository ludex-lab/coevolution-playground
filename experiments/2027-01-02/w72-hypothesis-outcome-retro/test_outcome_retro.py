#!/usr/bin/env python3
"""Unit tests on small synthetic fixtures only. No wall-clock timeouts, no network."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import outcome_retro as o
import run as r
import score as sc

TOOL = os.path.join(HERE, "outcome_retro.py")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def cli(*args):
    return subprocess.run([sys.executable, "-I", "-B", TOOL] + list(args),
                          capture_output=True, text=True, env=ENV)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def table(*rows):
    head = "# day\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n"
    return head + "".join(rows) + "\nfooter\n"


class ReaderTests(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(o.retro("H1 HELD (x); H2 FAILED (y)."), [("H1", "HELD"), ("H2", "FAILED")])

    def test_backticks(self):
        self.assertEqual(o.retro("`H1` FAILED (`gap=1/15`); `H3` HELD."), [("H1", "FAILED"), ("H3", "HELD")])

    def test_range(self):
        self.assertEqual(o.retro("v1: H1-H3 HELD."), [("H1", "HELD"), ("H2", "HELD"), ("H3", "HELD")])

    def test_range_from_zero(self):
        self.assertEqual(o.retro("H0-H2 FAILED."), [("H0", "FAILED"), ("H1", "FAILED"), ("H2", "FAILED")])

    def test_verdict_later_in_clause(self):
        self.assertEqual(o.retro("H1 share 3/5 HELD; H2 gap < 1/10 FAILED"),
                         [("H1", "HELD"), ("H2", "FAILED")])

    def test_period_ends_clause(self):
        self.assertEqual(o.retro("H1 was measured. Later HELD."), [])

    def test_probability_phrase_ignored(self):
        self.assertEqual(o.retro("P(H1 HELD | working) ~0.7"), [])

    def test_sanity_labels_ignored(self):
        self.assertEqual(o.retro("S1-S3 HELD; H1 FAILED."), [("H1", "FAILED")])

    def test_m_label(self):
        self.assertEqual(o.retro("M1 HELD (sanity check)"), [("M1", "HELD")])

    def test_lowercase_verdict_ignored(self):
        self.assertEqual(o.retro("M1 held 1.000"), [])

    def test_verdict_before_label(self):
        self.assertEqual(o.retro("FAILED on H2"), [("H2", "FAILED")])

    def test_caveats(self):
        self.assertEqual(o.caveats("largely fixed by construction; sanity check"),
                         ["construction", "sanity"])
        self.assertEqual(o.caveats("H5 HELD (reported only)"), ["reported_only"])

    def test_naive_counts_probability_phrase(self):
        self.assertEqual(o.naive("P(H1 HELD | working)"), [("H1", "HELD")])

    def test_naive_misses_range_and_m_label(self):
        self.assertEqual(o.naive("H1-H3 HELD"), [("H3", "HELD")])
        self.assertEqual(o.naive("M1 HELD"), [])

    def test_git_blob_formula(self):
        data = b"hello\n"
        want = hashlib.sha1(b"blob 6\0" + data).hexdigest()
        self.assertEqual(o.git_blob_sha(data), want)
        self.assertEqual(o.git_blob_sha(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")


class RowTests(unittest.TestCase):
    def fixture(self, root):
        write(os.path.join(root, "experiments", "2026-12-20", "README.md"),
              table("| [mb-x](mb-x/) | none | H1 FAILED: a. |\n",
                    "| `mb-y` | none | no outcome here |\n"))
        write(os.path.join(root, "experiments", "2026-12-10", "README.md"),
              table("| [mb-old](mb-old/) | none | H1 HELD |\n"))
        write(os.path.join(root, "experiments", "2027-01-02", "README.md"),
              table("| `mb-new` | none | H2 HELD |\n"))
        write(os.path.join(root, "experiments", "2026-12-21", "README.md"),
              "- [mb-list](mb-list/): H1 HELD\n")

    def test_rows_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            self.fixture(d)
            rows, blobs = o.read_days(d)
            self.assertEqual([(a, b, c) for a, b, c, _ in rows],
                             [("2026-12-20", "mb-x", "H1 FAILED: a."),
                              ("2026-12-20", "mb-y", "no outcome here")])
            self.assertEqual([b["path"] for b in blobs],
                             ["experiments/2026-12-20/README.md", "experiments/2026-12-21/README.md"])
            p = cli(d)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("mb-x | H1=FAILED", p.stdout)
            self.assertIn("mb-y | no_hypothesis_outcome_stated", p.stdout)
            self.assertNotIn("mb-new", p.stdout)
            self.assertNotIn("mb-old", p.stdout)
            self.assertIn("note: totals count stated outcomes, not experiments", p.stdout)

    def test_later_to_denied(self):
        with tempfile.TemporaryDirectory() as d:
            self.fixture(d)
            p = cli(d, "--to", "2027-01-02")
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, "")
            self.assertTrue(p.stderr.startswith("DENY: "))

    def test_date_window(self):
        with tempfile.TemporaryDirectory() as d:
            self.fixture(d)
            write(os.path.join(d, "experiments", "2026-12-22", "README.md"),
                  table("| [mb-z](mb-z/) | none | H3 HELD |\n"))
            self.assertEqual(len(o.read_rows(d, "2026-12-21")), 1)
            self.assertEqual(len(o.read_rows(d, None, "2026-12-21")), 2)

    def test_cli_deny(self):
        with tempfile.TemporaryDirectory() as d:
            for args in ([os.path.join(d, "missing")], [d, "--reader", "other"],
                         [d, "--from", "bad"], [d, "--unknown"], [d, "--to"], [d]):
                p = cli(*args)
                self.assertEqual(p.returncode, 2, args)
                self.assertEqual(p.stdout, "")
                self.assertTrue(p.stderr.startswith("DENY: "), p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_bad_row_denied(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "experiments", "2026-12-20", "README.md"),
                  "| [mb-x](mb-x/) | only two |\n")
            p = cli(d)
            self.assertEqual(p.returncode, 2)
            self.assertTrue(p.stderr.startswith("DENY: "))


class ScoreTests(unittest.TestCase):
    def test_r_label_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "labels.txt")
            write(p, "# comment\n2030-01-02 mb-x | H1=HELD(main) H1=FAILED(other) | sanity\n"
                     "2030-01-02 mb-y | - |\n")
            labels = sc.load_r_labels(p)
            self.assertEqual(labels[("2030-01-02", "mb-x")], Counter({("H1", "HELD"): 1, ("H1", "FAILED"): 1}))
            self.assertEqual(labels[("2030-01-02", "mb-y")], Counter())

    def test_reviewer_label_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "labels.txt")
            write(p, "Format: date | slug | outcomes | caveats noted\n\n"
                     "2030-01-02 | mb-a | (none; vocabulary only) |\n"
                     "2030-01-02 | mb-b | H1 HELD (main), H1 FAILED (sensitivity) |\n"
                     "2030-01-03 | mb-c | H1 HELD, H2 HELD | sanity (H1); P(H1 HELD | ...) masked\n"
                     "2030-01-04 | mb-d | v1: H1 HELD, H2 HELD; v2: H0 FAILED, H1 FAILED | sanity (S only)\n"
                     "2030-01-05 | mb-e | M1 HELD, H1 HELD, H2 FAILED | sanity (M1)\n")
            labels = sc.load_reviewer_labels(p)
            self.assertEqual(len(labels), 5)
            self.assertEqual(labels[("2030-01-02", "mb-a")], Counter())
            self.assertEqual(labels[("2030-01-02", "mb-b")], Counter({("H1", "HELD"): 1, ("H1", "FAILED"): 1}))
            self.assertEqual(labels[("2030-01-03", "mb-c")], Counter({("H1", "HELD"): 1, ("H2", "HELD"): 1}))
            self.assertEqual(labels[("2030-01-04", "mb-d")],
                             Counter({("H1", "HELD"): 1, ("H2", "HELD"): 1, ("H0", "FAILED"): 1, ("H1", "FAILED"): 1}))
            self.assertEqual(labels[("2030-01-05", "mb-e")],
                             Counter({("M1", "HELD"): 1, ("H1", "HELD"): 1, ("H2", "FAILED"): 1}))

    def test_multiset_match(self):
        self.assertNotEqual(Counter([("H1", "HELD")]), Counter([("H1", "HELD"), ("H1", "HELD")]))
        self.assertEqual(Counter([("H2", "FAILED"), ("H1", "HELD")]),
                         Counter([("H1", "HELD"), ("H2", "FAILED")]))

    def test_split(self):
        self.assertEqual(sc.split_of("2026-12-23"), "dev")
        self.assertEqual(sc.split_of("2026-12-24"), "held_out")


class EvidenceTests(unittest.TestCase):
    SHA = "a" * 40

    def test_good(self):
        line = self.SHA + "\trefs/heads/some/branch"
        self.assertEqual(r.validate_evidence(self.SHA, line + "\n"), line)

    def test_bad(self):
        for commit1, text in (
            ("a" * 39, "a" * 39 + "\trefs/heads/b"),
            (self.SHA, self.SHA + " refs/heads/b"),
            (self.SHA, self.SHA + "\trefs/heads/b\nextra"),
            (self.SHA, "b" * 40 + "\trefs/heads/b"),
            (self.SHA, self.SHA + "\trefs/tags/b"),
        ):
            with self.assertRaises(r.Denial):
                r.validate_evidence(commit1, text)

    def test_out_inside_folder_denied(self):
        with self.assertRaises(r.Denial):
            r.validate_out(os.path.join(HERE, "scratch-out"))


if __name__ == "__main__":
    unittest.main()
