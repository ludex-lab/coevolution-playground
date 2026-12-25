"""Unit and experiment verification tests for mb-memory-drift-scope (v2)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import commit_order_check as coc  # noqa: E402
import memory_drift as md  # noqa: E402
import run_experiment as rexp  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace')}")


def _write_sums(exp_dir: Path) -> None:
    tracked = sorted(
        p.name
        for p in exp_dir.iterdir()
        if p.is_file() and p.name != "SHA256SUMS" and not p.name.endswith(".pyc")
    )
    lines = []
    for name in tracked:
        digest = hashlib.sha256((exp_dir / name).read_bytes()).hexdigest()
        lines.append(f"{digest}  {name}")
    (exp_dir / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_temp_repo(root: Path, with_v1_prefix: bool = False) -> Path:
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.name", "Test Runner")
    _git(root, "config", "user.email", "test@example.invalid")

    exp_dir = root / "experiments" / "2026-12-25" / "mb-memory-drift-scope"
    exp_dir.mkdir(parents=True, exist_ok=True)

    if with_v1_prefix:
        (exp_dir / "PREREG.md").write_text("# v1 prereg\n", encoding="utf-8")
        (exp_dir / "memory_drift.py").write_text("# v1\n", encoding="utf-8")
        _git(root, "add", ".")
        _git(root, "commit", "--message", "v1 prereg")

        (exp_dir / "results.json").write_text("{}\n", encoding="utf-8")
        _git(root, "add", ".")
        _git(root, "commit", "--message", "v1 results")

    for fname in coc.PREREG_FILES:
        shutil.copy2(HERE / fname, exp_dir / fname)
    _git(root, "add", ".")
    _git(root, "commit", "--message", "prereg v2")
    return exp_dir


def _add_results_commit(root: Path, exp_dir: Path) -> None:
    rexp.run_and_write(exp_dir, seed=20001)
    (exp_dir / "README.md").write_text("# Toy README\n", encoding="utf-8")
    _write_sums(exp_dir)
    _git(root, "add", ".")
    _git(root, "commit", "--message", "results v2")


class TestMemoryDriftCore(unittest.TestCase):
    def test_determinism_same_seed(self) -> None:
        r1 = md.run_benchmark(20001)
        r2 = md.run_benchmark(20001)
        self.assertEqual(r1, r2)

    def test_no_drift_zero_error_across_separated_slices(self) -> None:
        r = md.run_benchmark(20005)
        nd = r["arms"]["no_drift"]
        self.assertEqual(nd["target_acc"], 1.0)
        self.assertEqual(nd["adjacent_acc"], 1.0)
        self.assertEqual(nd["compound_acc"], 1.0)
        self.assertEqual(r["metrics"]["no_drift_error"], 0.0)
        self.assertNotIn("intact_acc", nd)

    def test_slice_separation_in_episode_queries(self) -> None:
        import random

        ep = md.build_episode(random.Random(20009), 0)
        self.assertEqual(len(ep.target_queries), md.QUERIES_PER_SLICE)
        self.assertEqual(len(ep.adjacent_queries), md.QUERIES_PER_SLICE)
        self.assertEqual(len(ep.compound_queries), md.QUERIES_PER_SLICE)
        for q in ep.target_queries:
            self.assertEqual([p.clause_id for p in q.parts], ["C1"])
        for q in ep.adjacent_queries:
            self.assertEqual(len(q.parts), 1)
            self.assertNotEqual(q.parts[0].clause_id, "C1")
        for q in ep.compound_queries:
            cids = [p.clause_id for p in q.parts]
            self.assertEqual(len(cids), 2)
            self.assertEqual(cids[0], "C1")
            self.assertNotEqual(cids[1], "C1")

    def test_sanity_checks_ok_on_sample_seeds(self) -> None:
        for seed in (20001, 20010, 20020):
            r = md.run_benchmark(seed)
            sanity = md.evaluate_sanity_checks(r)
            for sid in ("S1", "S2", "S3"):
                self.assertEqual(sanity[sid]["verdict"], "OK", f"seed={seed} {sid}")

    def test_hypothesis_metrics_non_constant_and_distinct(self) -> None:
        results = [md.run_benchmark(s) for s in range(20001, 20031)]
        h1 = [r["metrics"]["h1_scoped_target_recovery"] for r in results]
        h2 = [r["metrics"]["h2_scoped_compound_acc"] for r in results]
        h3 = [r["metrics"]["h3_scan_cost_ratio"] for r in results]
        self.assertGreater(max(h1) - min(h1), 0.05)
        self.assertGreater(max(h2) - min(h2), 0.05)
        self.assertGreater(max(h3) - min(h3), 0.03)
        self.assertNotEqual(h1, h2)
        self.assertNotEqual(h1, h3)
        self.assertNotEqual(h2, h3)

    def test_master_seed_v2_derivation(self) -> None:
        expected = int(
            hashlib.sha256(b"mb-2026-12-25/memory-drift-scope/v2").hexdigest()[:8],
            16,
        )
        self.assertEqual(md.MASTER_SEED_V2, expected)


class TestCommitOrderCheck(unittest.TestCase):
    def test_positive_two_commit_sequence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root, with_v1_prefix=False)
            rc_pending, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc_pending, 3)

            _add_results_commit(root, exp_dir)
            rc_ok, msg = coc.check_commit_order(exp_dir)
            self.assertEqual(rc_ok, 0, msg)

    def test_positive_four_commit_v1_to_v2_sequence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root, with_v1_prefix=True)
            rc_pending, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc_pending, 3)

            _add_results_commit(root, exp_dir)
            rc_ok, msg = coc.check_commit_order(exp_dir)
            self.assertEqual(rc_ok, 0, msg)

    def test_neg1_modify_prereg_after_results(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            (exp_dir / "PREREG.md").write_text("# tampered\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "tamper prereg")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg2_modify_code_after_results(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            with (exp_dir / "memory_drift.py").open("a", encoding="utf-8") as fh:
                fh.write("\n# post-results edit\n")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "tamper code")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg3_modify_then_revert_prereg(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            orig = (exp_dir / "PREREG.md").read_text(encoding="utf-8")
            (exp_dir / "PREREG.md").write_text(orig + "\n# sneaky edit\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "edit prereg")
            (exp_dir / "PREREG.md").write_text(orig, encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "revert prereg")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg4_modify_then_revert_code(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            orig = (exp_dir / "memory_drift.py").read_text(encoding="utf-8")
            (exp_dir / "memory_drift.py").write_text(orig + "\n# sneaky edit\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "edit code")
            (exp_dir / "memory_drift.py").write_text(orig, encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--message", "revert code")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg5_delete_results_in_commit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            (exp_dir / "results.json").unlink()
            _git(root, "add", "-A")
            _git(root, "commit", "--message", "delete results")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg6_delete_results_on_disk(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            (exp_dir / "results.json").unlink()
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg7_uncommitted_modification_in_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            with (exp_dir / "memory_drift.py").open("a", encoding="utf-8") as fh:
                fh.write("\n# dirty worktree\n")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg8_staged_modification_in_index(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            with (exp_dir / "PREREG.md").open("a", encoding="utf-8") as fh:
                fh.write("\n# staged edit\n")
            _git(root, "add", str(exp_dir / "PREREG.md"))
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)

    def test_neg9_mismatched_prereg_sha256_pins(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exp_dir = _build_temp_repo(root)
            _add_results_commit(root, exp_dir)
            res_path = exp_dir / "results.json"
            data = json.loads(res_path.read_text(encoding="utf-8"))
            data["prereg_sha256_pins"]["PREREG.md"] = "0" * 64
            res_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            _write_sums(exp_dir)
            _git(root, "add", ".")
            _git(root, "commit", "--message", "bad pins")
            rc, _ = coc.check_commit_order(exp_dir)
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
