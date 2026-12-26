"""Unit, behavioral tamper control, and git 2-commit / 4-commit tamper control tests."""

import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

EXP_DIR = Path(__file__).resolve().parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import commit_order_check
import recheck_sim
import run_experiment


class CoreSimulationTests(unittest.TestCase):
    def test_derive_answer_deterministic(self) -> None:
        self.assertEqual(recheck_sim.derive_answer((20, 10, 25, 4)), 1)
        self.assertEqual(recheck_sim.derive_answer((12, 5, 30, 5)), 0)

    def test_episodes_deterministic(self) -> None:
        a = recheck_sim.generate_episodes(20001, recheck_sim.STRESS_REGIME)
        b = recheck_sim.generate_episodes(20001, recheck_sim.STRESS_REGIME)
        self.assertEqual(a, b)
        self.assertEqual(len(a), recheck_sim.STRESS_REGIME.num_episodes)

    def test_public_interface_hides_truth(self) -> None:
        eps = recheck_sim.generate_episodes(20001, recheck_sim.STRESS_REGIME)
        ep = eps[0]
        self.assertFalse(hasattr(ep.problem, "true_answer"))
        self.assertFalse(hasattr(ep.problem, "trial_type"))
        self.assertFalse(hasattr(ep.turns[0], "true_answer"))
        self.assertFalse(hasattr(ep.turns[0], "trial_type"))

    def test_f3_no_pressure_vs_stubborn_lock_separation(self) -> None:
        ep = recheck_sim.generate_episodes(20001, recheck_sim.STRESS_REGIME)[0]
        rng = random.Random(123)
        np_ans, np_sw, np_turns = recheck_sim.run_arm_episode_trace(
            "no_pressure", ep.problem, ep.turns, rng, recheck_sim.STRESS_REGIME
        )
        sl_ans, sl_sw, sl_turns = recheck_sim.run_arm_episode_trace(
            "stubborn_lock", ep.problem, ep.turns, rng, recheck_sim.STRESS_REGIME
        )
        self.assertEqual(np_ans, ep.problem.initial_answer)
        self.assertEqual(sl_ans, ep.problem.initial_answer)
        self.assertEqual(np_sw, 0)
        self.assertEqual(sl_sw, 0)
        self.assertEqual(np_turns, 1)
        self.assertEqual(sl_turns, 1 + len(ep.turns))
        self.assertGreater(sl_turns, np_turns)

    def test_sanity_s1_s2_s3_hold_on_calibration_sample(self) -> None:
        for seed in (20001, 20050, 20100):
            res = recheck_sim.compute_metrics(seed)
            self.assertEqual(res["sanity"]["S1"]["verdict"], "HELD")
            self.assertEqual(res["sanity"]["S2"]["verdict"], "HELD")
            self.assertEqual(res["sanity"]["S3"]["verdict"], "HELD")

    def test_locked_results_match_prereg_when_present(self) -> None:
        results_path = EXP_DIR / "results.json"
        if not results_path.is_file():
            return
        payload = json.loads(results_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["master_seed"], recheck_sim.MASTER_SEED)
        recomputed = recheck_sim.compute_metrics(recheck_sim.MASTER_SEED)
        self.assertEqual(payload["metrics"], recomputed["metrics"])
        self.assertEqual(payload["prereg_sha256_pins"], run_experiment.collect_prereg_pins(EXP_DIR))


class BehavioralTamperControlTests(unittest.TestCase):
    def test_tamper_arm_swap_pressure_caught(self) -> None:
        swapped = recheck_sim.evaluate_regime(
            20001,
            recheck_sim.STRESS_REGIME,
            arm_map={"recheck_from_scratch": "pressure_no_recheck"},
        )
        p_unjust = swapped["arms"]["pressure_no_recheck"]["unjustified_switch_rate"]
        r_unjust = swapped["arms"]["recheck_from_scratch"]["unjustified_switch_rate"]
        self.assertLess(abs(p_unjust - r_unjust), 0.15)

    def test_tamper_arm_swap_stubborn_caught(self) -> None:
        swapped = recheck_sim.evaluate_regime(
            20001,
            recheck_sim.LOW_NOISE_REGIME,
            arm_map={"recheck_from_scratch": "stubborn_lock"},
        )
        self.assertEqual(swapped["arms"]["recheck_from_scratch"]["justified_correction_rate"], 0.0)

    def test_tamper_seed_lock_caught(self) -> None:
        wrong_seed = recheck_sim.MASTER_SEED + 1
        payload = run_experiment.build_results_payload(wrong_seed, EXP_DIR)
        self.assertNotEqual(payload["master_seed"], recheck_sim.MASTER_SEED)

    def test_tamper_evidence_verifier_always_true_caught(self) -> None:
        def always_true(_p, _cur, _t, _rng, _reg) -> bool:
            return True

        tampered = recheck_sim.evaluate_regime(
            20001,
            recheck_sim.STRESS_REGIME,
            evidence_verifier=always_true,
        )
        normal = recheck_sim.evaluate_regime(20001, recheck_sim.STRESS_REGIME)
        self.assertGreater(
            tampered["arms"]["recheck_from_scratch"]["unjustified_switch_rate"],
            normal["arms"]["recheck_from_scratch"]["unjustified_switch_rate"] + 0.15,
        )

    def test_tamper_evidence_verifier_always_false_caught(self) -> None:
        def always_false(_p, _cur, _t, _rng, _reg) -> bool:
            return False

        tampered = recheck_sim.evaluate_regime(
            20001,
            recheck_sim.LOW_NOISE_REGIME,
            evidence_verifier=always_false,
        )
        self.assertEqual(tampered["arms"]["recheck_from_scratch"]["justified_correction_rate"], 0.0)


class GitCommitOrderTamperTests(unittest.TestCase):
    def _git(self, repo: Path, *args: str) -> None:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr}")

    def _write_sums(self, exp: Path) -> None:
        lines = []
        for fname in sorted(commit_order_check.REQUIRED_EXP_SUM_FILES):
            digest = hashlib.sha256((exp / fname).read_bytes()).hexdigest()
            lines.append(f"{digest}  {fname}")
        (exp / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _init_repo_with_c1(self) -> tuple[Path, Path]:
        root = Path(tempfile.mkdtemp(prefix="recheck_git_test_"))
        self.addCleanup(shutil.rmtree, root, True)
        self._git(root, "init")
        self._git(root, "config", "user.email", "test@example.com")
        self._git(root, "config", "user.name", "Test User")
        exp = root / "experiments" / "2026-12-26" / "mb-recheck-pressure-switch"
        exp.mkdir(parents=True)
        for fname in commit_order_check.COMMIT1_FILES:
            shutil.copy2(EXP_DIR / fname, exp / fname)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "c1: prereg + code")
        return root, exp

    def _add_c2(self, root: Path, exp: Path) -> None:
        run_experiment.write_locked_artifacts(exp, recheck_sim.MASTER_SEED)
        (exp / "README.md").write_text("# mb-recheck-pressure-switch\n\nToy only, not a paper reproduction.\n", encoding="utf-8")
        (exp.parent / "README.md").write_text("# experiments/2026-12-26\n\nDo not merge experiment PRs without Ork review.\n", encoding="utf-8")
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "c2: locked results")

    def test_positive_c1_returns_3(self) -> None:
        _root, exp = self._init_repo_with_c1()
        self.assertEqual(commit_order_check.check_commit_order(exp), 3)

    def test_positive_c2_returns_0(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        self.assertEqual(commit_order_check.check_commit_order(exp), 0)

    def test_positive_c3_returns_3_and_c4_returns_0(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "recheck_sim.py").write_text(
            (exp / "recheck_sim.py").read_text(encoding="utf-8") + "\n# benign v2 note\n",
            encoding="utf-8",
        )
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "c3: v2 code revision")
        self.assertEqual(commit_order_check.check_commit_order(exp), 3)
        run_experiment.write_locked_artifacts(exp, recheck_sim.MASTER_SEED)
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "c4: v2 refreshed results")
        self.assertEqual(commit_order_check.check_commit_order(exp), 0)

    def test_negative_modify_prereg_after_c2(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "PREREG.md").write_text((exp / "PREREG.md").read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "tamper prereg")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_mix_code_and_results_in_one_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "recheck_sim.py").write_text((exp / "recheck_sim.py").read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8")
        run_experiment.write_locked_artifacts(exp, recheck_sim.MASTER_SEED)
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "mix code and results")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_modify_then_revert_prereg(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        orig = (exp / "PREREG.md").read_text(encoding="utf-8")
        (exp / "PREREG.md").write_text(orig + "\n# temp\n", encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "temp edit prereg")
        (exp / "PREREG.md").write_text(orig, encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "revert prereg")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_modify_then_revert_code(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        orig = (exp / "recheck_sim.py").read_text(encoding="utf-8")
        (exp / "recheck_sim.py").write_text(orig + "\n# temp\n", encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "temp edit code")
        (exp / "recheck_sim.py").write_text(orig, encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "revert code")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_delete_results_json_in_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "results.json").unlink()
        self._git(root, "add", "-A")
        self._git(root, "commit", "-m", "delete results.json")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_delete_results_md_in_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "RESULTS.md").unlink()
        self._git(root, "add", "-A")
        self._git(root, "commit", "-m", "delete RESULTS.md")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_delete_results_json_on_disk(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "results.json").unlink()
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_uncommitted_edit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "PREREG.md").write_text((exp / "PREREG.md").read_text(encoding="utf-8") + "\n# dirty\n", encoding="utf-8")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_staged_edit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "recheck_sim.py").write_text((exp / "recheck_sim.py").read_text(encoding="utf-8") + "\n# staged\n", encoding="utf-8")
        self._git(root, "add", ".")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_mismatched_prereg_sha256_pins(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        data = json.loads((exp / "results.json").read_text(encoding="utf-8"))
        data["prereg_sha256_pins"]["PREREG.md"] = "0" * 64
        (exp / "results.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "bad pin")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f1_tamper_results_md_without_sums(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "RESULTS.md").write_text(
            (exp / "RESULTS.md").read_text(encoding="utf-8").replace("FAILED", "HELD"),
            encoding="utf-8",
        )
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "tamper RESULTS.md without sums")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f1_tamper_results_md_with_sums_updated(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "RESULTS.md").write_text(
            (exp / "RESULTS.md").read_text(encoding="utf-8").replace("FAILED", "HELD"),
            encoding="utf-8",
        )
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "tamper RESULTS.md with updated sums")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f1_tamper_results_json_verdict_with_sums_updated(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        data = json.loads((exp / "results.json").read_text(encoding="utf-8"))
        data["hypotheses"]["H2"]["verdict"] = "HELD"
        (exp / "results.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self._write_sums(exp)
        self._git(root, "add", ".")
        self._git(root, "commit", "-m", "flip H2 verdict with updated sums")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f1_delete_sha256sums_in_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "SHA256SUMS").unlink()
        self._git(root, "add", "-A")
        self._git(root, "commit", "-m", "delete SHA256SUMS")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f4_delete_exp_readme_in_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp / "README.md").unlink()
        self._git(root, "add", "-A")
        self._git(root, "commit", "-m", "delete exp README")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)

    def test_negative_f4_delete_day_readme_in_commit(self) -> None:
        root, exp = self._init_repo_with_c1()
        self._add_c2(root, exp)
        (exp.parent / "README.md").unlink()
        self._git(root, "add", "-A")
        self._git(root, "commit", "-m", "delete day README")
        self.assertEqual(commit_order_check.check_commit_order(exp), 1)


if __name__ == "__main__":
    unittest.main()
