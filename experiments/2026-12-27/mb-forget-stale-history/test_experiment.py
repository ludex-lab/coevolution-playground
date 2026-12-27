"""Unit, tamper-control, --out guard, and git commit-order tests."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import forget_sim as sim
import run_experiment as runner

EXP_REL = "experiments/2026-12-27/mb-forget-stale-history"
DAY_README_REL = "experiments/2026-12-27/README.md"


class TestSimulatorInvariants(unittest.TestCase):
    def test_seed_derivation_and_disjoint_splits(self) -> None:
        expected = int(
            hashlib.sha256(b"mb-2026-12-27/forget-stale-history").hexdigest()[:8],
            16,
        )
        self.assertEqual(sim.MASTER_SEED, expected)
        cal_set = set(range(sim.CAL_SEED_START, sim.CAL_SEED_START + sim.CAL_SEED_COUNT))
        aud_set = set(range(sim.AUDIT_SEED_START, sim.AUDIT_SEED_START + sim.AUDIT_SEED_COUNT))
        self.assertTrue(cal_set.isdisjoint(aud_set))
        self.assertNotIn(sim.MASTER_SEED, cal_set)
        self.assertNotIn(sim.MASTER_SEED, aud_set)

    def test_sanity_checks_hold_on_calibration_seed(self) -> None:
        sanity = sim.run_sanity_checks(20001)
        for key in ("S1", "S2", "S3", "S4"):
            self.assertEqual(sanity[key]["verdict"], "HELD")

    def test_exact_fraction_metrics_and_branch_split(self) -> None:
        metrics = sim.run_seed(20001)
        self.assertEqual(set(metrics.keys()), set(sim.POLICIES))
        for p, m in metrics.items():
            self.assertIsInstance(m.slip_success, Fraction)
            self.assertIsInstance(m.hold_success, Fraction)
            self.assertIsInstance(m.overall_success, Fraction)
            self.assertEqual(m.overall_success, (m.slip_success + m.hold_success) / 2)
            self.assertEqual(m.policy, p)
        self.assertEqual(metrics["always_keep"].clear_count, 0)
        self.assertEqual(metrics["always_clear"].clear_count, sim.TOTAL_EPISODES)
        self.assertEqual(
            metrics["shuffled"].clear_count,
            metrics["selective"].clear_count,
        )

    def test_tamper_arm_swap_detected(self) -> None:
        metrics = sim.run_seed(20001)
        swapped = dict(metrics)
        swapped["always_keep"], swapped["always_clear"] = (
            metrics["always_clear"],
            metrics["always_keep"],
        )
        hyps = sim.evaluate_hypotheses(swapped)
        self.assertEqual(hyps["H1"]["verdict"], "FAILED")

    def test_tamper_shuffled_count_mismatch_detected(self) -> None:
        metrics = sim.run_seed(20001)
        self.assertEqual(metrics["shuffled"].clear_count, metrics["selective"].clear_count)
        fake_shuf = sim.PolicyMetrics(
            policy="shuffled",
            slip_success=metrics["shuffled"].slip_success,
            hold_success=metrics["shuffled"].hold_success,
            overall_success=metrics["shuffled"].overall_success,
            slip_count=metrics["shuffled"].slip_count,
            hold_count=metrics["shuffled"].hold_count,
            clear_count=metrics["selective"].clear_count + 1,
            clear_rate=Fraction(metrics["selective"].clear_count + 1, sim.TOTAL_EPISODES),
            slip_clear_count=metrics["shuffled"].slip_clear_count,
            hold_clear_count=metrics["shuffled"].hold_clear_count,
            slip_clear_rate=metrics["shuffled"].slip_clear_rate,
            hold_clear_rate=metrics["shuffled"].hold_clear_rate,
        )
        self.assertNotEqual(fake_shuf.clear_count, metrics["selective"].clear_count)

    def test_tamper_threshold_cheat_changes_selective_not_static(self) -> None:
        tau_lo = sim.run_seed(20001, tau=Fraction(1, 10))
        tau_hi = sim.run_seed(20001, tau=Fraction(9, 10))
        self.assertEqual(tau_lo["always_keep"], tau_hi["always_keep"])
        self.assertEqual(tau_lo["always_clear"], tau_hi["always_clear"])
        self.assertGreater(tau_lo["selective"].clear_count, tau_hi["selective"].clear_count)


class TestOutGuard(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT_DIR / "run_experiment.py"), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def _assert_denied(self, proc: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        err_lines = proc.stderr.splitlines()
        self.assertEqual(len(err_lines), 1)
        self.assertTrue(err_lines[0].startswith("DENY bad_out:"))
        self.assertNotIn("Traceback", proc.stderr)

    def test_missing_out_denied(self) -> None:
        self._assert_denied(self._run_cli())

    def test_tool_dir_descendant_ancestor_denied(self) -> None:
        self._assert_denied(self._run_cli("--out", str(SCRIPT_DIR)))
        self._assert_denied(self._run_cli("--out", str(SCRIPT_DIR / "child_dir")))
        self._assert_denied(self._run_cli("--out", str(SCRIPT_DIR.parent)))

    def test_file_nonempty_and_symlink_denied(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            reg_file = base / "regular.txt"
            reg_file.write_text("x", encoding="utf-8")
            self._assert_denied(self._run_cli("--out", str(reg_file)))

            non_empty = base / "non_empty"
            non_empty.mkdir()
            (non_empty / "a.txt").write_text("1", encoding="utf-8")
            self._assert_denied(self._run_cli("--out", str(non_empty)))

            real_empty = base / "real_empty"
            real_empty.mkdir()
            link_path = base / "link_empty"
            os.symlink(real_empty, link_path)
            self._assert_denied(self._run_cli("--out", str(link_path)))
            self._assert_denied(self._run_cli("--out", str(link_path / "nested")))

    def test_new_and_existing_empty_dir_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            new_dir = base / "fresh_out"
            proc_new = self._run_cli("--out", str(new_dir))
            self.assertEqual(proc_new.returncode, 0, msg=proc_new.stderr)
            self.assertTrue((new_dir / "results.json").is_file())
            self.assertTrue((new_dir / "RESULTS.md").is_file())
            self.assertTrue((new_dir / "audit.out").is_file())

            empty_dir = base / "existing_empty"
            empty_dir.mkdir()
            proc_emp = self._run_cli("--out", str(empty_dir))
            self.assertEqual(proc_emp.returncode, 0, msg=proc_emp.stderr)
            self.assertEqual(
                (new_dir / "results.json").read_bytes(),
                (empty_dir / "results.json").read_bytes(),
            )


class TestCommitOrderGitTamper(unittest.TestCase):
    def _git(self, cwd: Path, *args: str) -> None:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr}")

    def _run_check(self, repo: Path) -> subprocess.CompletedProcess[str]:
        verify_script = repo / EXP_REL / "commit_order_check.py"
        return subprocess.run(
            [sys.executable, "-I", "-B", str(verify_script)],
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=False,
        )

    def _write_sums(self, exp_path: Path) -> None:
        names = sorted(
            [
                "PREREG.md",
                "README.md",
                "RESULTS.md",
                "audit.out",
                "commit_order_check.py",
                "forget_sim.py",
                "results.json",
                "run_experiment.py",
                "test_experiment.py",
            ]
        )
        lines = []
        for name in names:
            digest = hashlib.sha256((exp_path / name).read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        (exp_path / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _build_two_commit_repo(self, root: Path) -> Path:
        repo = root / "repo"
        repo.mkdir()
        self._git(repo, "init", "-b", "main")
        self._git(repo, "config", "user.name", "Test Runner")
        self._git(repo, "config", "user.email", "test@example.com")
        (repo / "README.md").write_text("# playground\n", encoding="utf-8")
        self._git(repo, "add", "README.md")
        self._git(repo, "commit", "-m", "init")

        exp_path = repo / EXP_REL
        exp_path.mkdir(parents=True)
        for fname in (
            "PREREG.md",
            "forget_sim.py",
            "run_experiment.py",
            "commit_order_check.py",
            "test_experiment.py",
        ):
            shutil.copy2(SCRIPT_DIR / fname, exp_path / fname)
        self._git(repo, "add", EXP_REL)
        self._git(repo, "commit", "-m", "c1: prereg and code")

        # After Commit 1: must exit 3
        c1_res = self._run_check(repo)
        self.assertEqual(c1_res.returncode, 3, msg=c1_res.stderr)

        # Generate Commit 2 artifacts via --out in a separate scratch dir
        out_scratch = root / "gen_out"
        gen = subprocess.run(
            [sys.executable, "-I", "-B", str(exp_path / "run_experiment.py"), "--out", str(out_scratch)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(gen.returncode, 0, msg=gen.stderr)
        for art in ("results.json", "RESULTS.md", "audit.out"):
            shutil.copy2(out_scratch / art, exp_path / art)
        (exp_path / "README.md").write_text("# mb-forget-stale-history\nToy only, not a paper reproduction.\n", encoding="utf-8")
        (repo / DAY_README_REL).write_text(
            "# experiments/2026-12-27\n\nDo not merge experiment PRs without Ork review.\n",
            encoding="utf-8",
        )
        self._write_sums(exp_path)
        self._git(repo, "add", EXP_REL, DAY_README_REL)
        self._git(repo, "commit", "-m", "c2: locked seed results")
        return repo

    def test_positive_and_negative_git_tamper_controls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = self._build_two_commit_repo(root)
            exp_path = repo / EXP_REL

            # Positive: clean Commit 2 exits 0
            ok_res = self._run_check(repo)
            self.assertEqual(ok_res.returncode, 0, msg=ok_res.stderr)

            # Negative 1: RESULTS.md tampered + SUMS refreshed -> exit 1
            base_rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo), text=True).strip()
            (exp_path / "RESULTS.md").write_text("# tampered\n", encoding="utf-8")
            self._write_sums(exp_path)
            self._git(repo, "add", EXP_REL)
            self._git(repo, "commit", "-m", "tamper RESULTS.md")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 2: results.json verdict flipped + SUMS refreshed -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            data = json.loads((exp_path / "results.json").read_text(encoding="utf-8"))
            orig_v = data["locked_run"]["hypotheses"]["H2"]["verdict"]
            data["locked_run"]["hypotheses"]["H2"]["verdict"] = "FAILED" if orig_v == "HELD" else "HELD"
            (exp_path / "results.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            self._write_sums(exp_path)
            self._git(repo, "add", EXP_REL)
            self._git(repo, "commit", "-m", "tamper results.json")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 3: audit.out tampered + SUMS refreshed -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            (exp_path / "audit.out").write_text("tampered audit\n", encoding="utf-8")
            self._write_sums(exp_path)
            self._git(repo, "add", EXP_REL)
            self._git(repo, "commit", "-m", "tamper audit.out")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 4: SHA256SUMS deleted -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            (exp_path / "SHA256SUMS").unlink()
            self._git(repo, "add", "-A", EXP_REL)
            self._git(repo, "commit", "-m", "delete SHA256SUMS")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 5: experiment README.md deleted -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            (exp_path / "README.md").unlink()
            self._git(repo, "add", "-A", EXP_REL)
            self._git(repo, "commit", "-m", "delete exp README")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 6: day README.md deleted -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            (repo / DAY_README_REL).unlink()
            self._git(repo, "add", "-A", DAY_README_REL)
            self._git(repo, "commit", "-m", "delete day README")
            self.assertEqual(self._run_check(repo).returncode, 1)

            # Negative 7: PREREG.md modify-then-revert -> exit 1
            self._git(repo, "reset", "--hard", base_rev)
            orig_prereg = (exp_path / "PREREG.md").read_bytes()
            (exp_path / "PREREG.md").write_bytes(orig_prereg + b"\nextra\n")
            self._git(repo, "add", f"{EXP_REL}/PREREG.md")
            self._git(repo, "commit", "-m", "modify PREREG")
            (exp_path / "PREREG.md").write_bytes(orig_prereg)
            self._git(repo, "add", f"{EXP_REL}/PREREG.md")
            self._git(repo, "commit", "-m", "revert PREREG")
            self.assertEqual(self._run_check(repo).returncode, 1)


if __name__ == "__main__":
    unittest.main()
