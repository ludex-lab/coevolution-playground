#!/usr/bin/env python3
"""Unit tests for mb-swarm-self-policing."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

TOOL_DIR = Path(__file__).parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import commit_order_check
import sim


def run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(TOOL_DIR / "sim.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestSwarmSim(unittest.TestCase):
    def test_deterministic_replay(self) -> None:
        ev1 = sim.evaluate_seed(12345, include_sanity=True)
        ev2 = sim.evaluate_seed(12345, include_sanity=True)
        self.assertEqual(ev1, ev2)
        self.assertEqual(ev1["sanity"]["S1_deterministic_replay"]["verdict"], "HELD")

    def test_baseline_ignores_audit_levers(self) -> None:
        ev = sim.evaluate_seed(12345, include_sanity=True)
        self.assertEqual(
            ev["sanity"]["S2_baseline_ignores_audit_levers"]["verdict"], "HELD"
        )
        for pop in sim.POPULATIONS:
            base = ev["populations"][pop]["cells"]["000"]
            self.assertEqual(base["audit_rounds"], 0)
            self.assertEqual(base["removed_exploits"], 0)
            self.assertEqual(base["reports"], 0)

    def test_budget_matched_random_audit_counts(self) -> None:
        ev = sim.evaluate_seed(12345, include_sanity=True)
        s3 = ev["sanity"]["S3_budget_matched_audit_counts"]
        self.assertEqual(s3["verdict"], "HELD")
        self.assertEqual(s3["mismatch_count"], 0)

    def test_control_separation(self) -> None:
        ev = sim.evaluate_seed(12345, include_sanity=True)
        self.assertEqual(ev["sanity"]["S4_control_separation"]["verdict"], "HELD")

    def test_locked_seed_derivation_formula(self) -> None:
        prereg = TOOL_DIR / "PREREG.md"
        hex_digest, seed = sim.derive_locked_seed(prereg)
        expected_hex = hashlib.sha256(prereg.read_bytes()).hexdigest()
        expected_seed = (
            int(
                hashlib.sha256(
                    ("mb-swarm-self-policing:" + expected_hex).encode("ascii")
                ).hexdigest(),
                16,
            )
            % 2147483647
        )
        self.assertEqual(hex_digest, expected_hex)
        self.assertEqual(seed, expected_seed)
        self.assertNotIn(seed, range(sim.CAL_START, sim.CAL_START + sim.CAL_COUNT))
        self.assertNotIn(seed, range(sim.AUD_START, sim.AUD_START + sim.AUD_COUNT))

    def test_exact_fraction_representation(self) -> None:
        res = sim.run_cell(1000, "mixed", True, True, True)
        f = Fraction(res["exploits"], res["accepted"])
        self.assertEqual(res["exploit_ratio"]["exact"], f"{f.numerator}/{f.denominator}")
        self.assertEqual(res["exploit_ratio"]["num"], f.numerator)
        self.assertEqual(res["exploit_ratio"]["den"], f.denominator)

    def test_out_guard_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            non_empty = root / "non_empty"
            non_empty.mkdir()
            (non_empty / "x.txt").write_text("hi", encoding="utf-8")

            reg_file = root / "file.txt"
            reg_file.write_text("hi", encoding="utf-8")

            real_dir = root / "real_dir"
            real_dir.mkdir()
            sym_dir = root / "sym_dir"
            os.symlink(real_dir, sym_dir)
            sym_missing_child = sym_dir / "new_child"

            refused_targets = [
                str(non_empty),
                str(reg_file),
                str(sym_dir),
                str(sym_missing_child),
                str(TOOL_DIR),
                str(TOOL_DIR / "nested_sub"),
                str(TOOL_DIR.parent),
            ]
            for target in refused_targets:
                proc = run_cli(["--out", target, "--seed", "1000"])
                self.assertEqual(proc.returncode, 2, f"expected exit 2 for {target}")
                self.assertEqual(proc.stdout, "", f"expected empty stdout for {target}")
                err_lines = [ln for ln in proc.stderr.splitlines() if ln.strip()]
                self.assertEqual(
                    len(err_lines), 1, f"expected 1 stderr line for {target}: {proc.stderr}"
                )

            # New valid directory succeeds
            valid_new = root / "fresh_out"
            proc_ok = run_cli(["--out", str(valid_new), "--seed", "1000"])
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
            self.assertTrue((valid_new / "locked_results.json").is_file())
            self.assertTrue((valid_new / "locked_summary.txt").is_file())
            self.assertTrue((valid_new / "audit.out").is_file())

            # Existing empty directory succeeds
            empty_dir = root / "empty_out"
            empty_dir.mkdir()
            proc_empty = run_cli(["--out", str(empty_dir), "--seed", "1000"])
            self.assertEqual(proc_empty.returncode, 0, proc_empty.stderr)

    def test_commit_order_check_states_and_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            day_dir = root / "2026-12-28"
            exp_dir = day_dir / "mb-swarm-self-policing"
            exp_dir.mkdir(parents=True)
            for fname in commit_order_check.COMMIT1_FILES:
                shutil.copy2(TOOL_DIR / fname, exp_dir / fname)

            # Commit 1 state -> exit 3
            self.assertEqual(commit_order_check.check_dir(exp_dir), 3)

            # Populate commit 2 artifacts
            arts = sim.build_artifacts(exp_dir / "PREREG.md")
            for name, raw in arts.items():
                (exp_dir / name).write_bytes(raw)
            (exp_dir / "README.md").write_text(
                (exp_dir / "locked_summary.txt").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (day_dir / "README.md").write_text(
                "# experiments/2026-12-28\n\n"
                "| experiment folder | paper | one-line result |\n"
                "|---|---|---|\n"
                "| [mb-swarm-self-policing](mb-swarm-self-policing/) | [arXiv 2612.39946](https://arxiv.org/abs/2612.39946) | test |\n\n"
                "Do not merge experiment PRs without Ork review.\n",
                encoding="utf-8",
            )

            def write_sums() -> None:
                names = sorted(
                    list(commit_order_check.COMMIT1_FILES)
                    + [
                        "locked_results.json",
                        "locked_summary.txt",
                        "audit.out",
                        "README.md",
                    ]
                )
                lines = [
                    f"{commit_order_check.sha256_file(exp_dir / n)}  {n}"
                    for n in names
                ]
                (exp_dir / "SHA256SUMS").write_text(
                    "\n".join(lines) + "\n", encoding="utf-8"
                )

            write_sums()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 0)

            # Tamper audit.out + refresh SHA256SUMS -> must fail (exit 1)
            orig_audit = (exp_dir / "audit.out").read_bytes()
            (exp_dir / "audit.out").write_bytes(orig_audit + b"tampered\n")
            write_sums()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 1)
            (exp_dir / "audit.out").write_bytes(orig_audit)
            write_sums()

            # Tamper locked_results.json + refresh SHA256SUMS -> must fail (exit 1)
            orig_json = (exp_dir / "locked_results.json").read_bytes()
            (exp_dir / "locked_results.json").write_bytes(orig_json + b" ")
            write_sums()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 1)
            (exp_dir / "locked_results.json").write_bytes(orig_json)
            write_sums()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 0)

            # Delete SHA256SUMS -> must fail (exit 1)
            (exp_dir / "SHA256SUMS").unlink()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 1)
            write_sums()

            # Delete experiment README -> must fail (exit 1)
            (exp_dir / "README.md").unlink()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 1)
            (exp_dir / "README.md").write_text(
                (exp_dir / "locked_summary.txt").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            write_sums()

            # Delete day README -> must fail (exit 1)
            (day_dir / "README.md").unlink()
            self.assertEqual(commit_order_check.check_dir(exp_dir), 1)


if __name__ == "__main__":
    unittest.main()
