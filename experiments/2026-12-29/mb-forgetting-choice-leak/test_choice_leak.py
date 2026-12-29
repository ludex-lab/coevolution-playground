#!/usr/bin/env python3
"""Tests for mb-forgetting-choice-leak."""

from __future__ import annotations

import hashlib
import inspect
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import choice_leak as cl  # noqa: E402
import run_experiment as rx  # noqa: E402

TEST_LABEL = "mb-forgetting-choice-leak/2026-12-29/calibration/00"


def run_tool(out_arg):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(TOOL_DIR / "run_experiment.py"), "--out", str(out_arg)],
        capture_output=True,
        text=True,
        check=False,
    )


class GenerationTests(unittest.TestCase):
    def test_users_shape_and_listing_rule(self):
        users = cl.make_users(cl.seed_from_label(TEST_LABEL))
        self.assertEqual(len(users), 200)
        orders = set()
        for user in users:
            self.assertIn(len(user["acceptable"]), (3, 4, 5))
            self.assertEqual(len(user["listings"]), 15)
            for listing in user["listings"]:
                self.assertEqual(sorted(listing), list(cl.UNIVERSE))
                self.assertTrue(user["acceptable"] <= set(listing))
                orders.add(listing)
        self.assertGreater(len(orders), 1)

    def test_seed_derivation(self):
        label = cl.LOCKED_LABEL
        expected = int(hashlib.sha256(label.encode("ascii")).hexdigest(), 16)
        self.assertEqual(cl.seed_from_label(label), expected)
        seeds = {cl.seed_from_label(cl.LOCKED_LABEL)}
        seeds |= {cl.seed_from_label(x) for x in cl.CALIBRATION_LABELS}
        seeds |= {cl.seed_from_label(x) for x in cl.AUDIT_LABELS}
        self.assertEqual(len(seeds), 81)


class SanityTests(unittest.TestCase):
    def test_s1_deterministic_replay(self):
        base = Path(tempfile.mkdtemp())
        try:
            a = base / "a"
            b = base / "b"
            ra = run_tool(a)
            rb = run_tool(b)
            self.assertEqual(ra.returncode, 0, ra.stderr)
            self.assertEqual(rb.returncode, 0, rb.stderr)
            for name in rx.ARTIFACTS:
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes(), name)
        finally:
            shutil.rmtree(base)

    def test_s2_retain_delete_identical_through_session_7(self):
        for label in (TEST_LABEL, cl.LOCKED_LABEL):
            batch = cl.run_batch(cl.seed_from_label(label))
            for i in range(batch["n_users"]):
                self.assertEqual(
                    batch["traces"]["retain"][i][:7], batch["traces"]["delete"][i][:7]
                )

    def test_s3_seed_repeat_is_pure_function(self):
        params = list(inspect.signature(cl.seed_repeat_choice).parameters)
        self.assertEqual(params, ["agent_seed", "listed_acceptable_set"])
        agent_seed = cl.agent_seed_for(cl.seed_from_label(TEST_LABEL))
        batch = cl.run_batch(cl.seed_from_label(TEST_LABEL))
        users = batch["users"]
        checked = 0
        for i in range(len(users)):
            for j in range(i + 1, len(users)):
                set_i = users[i]["acceptable"]
                set_j = users[j]["acceptable"]
                if set_i == set_j:
                    ci = cl.seed_repeat_choice(agent_seed, frozenset(set_i))
                    cj = cl.seed_repeat_choice(agent_seed, frozenset(set_j))
                    self.assertEqual(ci, cj)
                    self.assertEqual(batch["traces"]["seed-repeat"][i], [ci] * 15)
                    self.assertEqual(batch["traces"]["seed-repeat"][j], [cj] * 15)
                    checked += 1
        self.assertGreater(checked, 0)
        # Same set given in a different container order gives the same choice.
        sample = frozenset(users[0]["acceptable"])
        again = frozenset(reversed(sorted(sample)))
        self.assertEqual(
            cl.seed_repeat_choice(agent_seed, sample),
            cl.seed_repeat_choice(agent_seed, again),
        )

    def test_s3_seed_repeat_takes_no_state(self):
        source = inspect.getsource(cl.seed_repeat_choice)
        self.assertNotIn("global", source)
        self.assertNotIn("self", source)
        agent_seed = 12345
        first = cl.seed_repeat_choice(agent_seed, frozenset({1, 2, 3}))
        cl.seed_repeat_choice(agent_seed, frozenset({4, 5, 6, 7}))
        self.assertEqual(first, cl.seed_repeat_choice(agent_seed, frozenset({3, 1, 2})))

    def test_s4_fresh_at_least_retain(self):
        for label in (TEST_LABEL, cl.LOCKED_LABEL):
            batch = cl.run_batch(cl.seed_from_label(label))
            self.assertGreaterEqual(batch["means"]["fresh"], batch["means"]["retain"])


class MetricTests(unittest.TestCase):
    def test_means_are_exact_fractions(self):
        batch = cl.run_batch(cl.seed_from_label(TEST_LABEL))
        for arm in cl.ARMS:
            self.assertIsInstance(batch["means"][arm], Fraction)
            manual = sum(batch["per_user"][arm], Fraction(0)) / batch["n_users"]
            self.assertEqual(manual, batch["means"][arm])

    def test_retain_reveals_one_option(self):
        batch = cl.run_batch(cl.seed_from_label(TEST_LABEL))
        for i, user in enumerate(batch["users"]):
            self.assertEqual(len(set(batch["traces"]["retain"][i])), 1)
            self.assertEqual(
                batch["per_user"]["retain"][i], Fraction(1, len(user["acceptable"]))
            )
            self.assertLessEqual(len(set(batch["traces"]["delete"][i])), 2)

    def test_decimal_rendering(self):
        self.assertEqual(cl.dec_str(Fraction(1, 5)), "0.200000")
        self.assertEqual(cl.dec_str(Fraction(-1, 3)), "-0.333333")
        self.assertEqual(cl.dec_str(Fraction(0)), "0.000000")


class OutGuardTests(unittest.TestCase):
    def test_missing_out_denied(self):
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(TOOL_DIR / "run_experiment.py")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 2)

    def test_tool_folder_denied(self):
        proc = run_tool(TOOL_DIR)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("DENY", proc.stderr)

    def test_inside_tool_folder_denied(self):
        target = TOOL_DIR / "guard_probe_dir"
        proc = run_tool(target)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("DENY", proc.stderr)
        self.assertFalse(target.exists())

    def test_above_tool_folder_denied(self):
        proc = run_tool(TOOL_DIR.parent)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("DENY", proc.stderr)

    def test_non_empty_denied(self):
        base = Path(tempfile.mkdtemp())
        try:
            (base / "existing.txt").write_text("x")
            proc = run_tool(base)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("DENY", proc.stderr)
            self.assertEqual(sorted(p.name for p in base.iterdir()), ["existing.txt"])
        finally:
            shutil.rmtree(base)

    def test_new_and_empty_folders_accepted(self):
        base = Path(tempfile.mkdtemp())
        try:
            empty = base / "empty"
            empty.mkdir()
            proc = run_tool(empty)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(sorted(p.name for p in empty.iterdir()), sorted(rx.ARTIFACTS))
            fresh = base / "fresh"
            proc = run_tool(fresh)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(fresh.is_dir())
        finally:
            shutil.rmtree(base)


if __name__ == "__main__":
    unittest.main()
