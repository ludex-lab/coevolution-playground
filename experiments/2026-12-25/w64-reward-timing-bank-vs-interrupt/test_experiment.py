"""Unit, fixture, determinism, plus commit-order tamper tests for W64 (stdlib only)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True

H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)

import commit_order_check as COC
import reward_timing as R

MASTER_SEED = 2647255954


def make_sibling_scratch(label):
    tag = str(os.getpid())
    base = os.path.join(os.path.dirname(H), f"_w64_test_{label}_{tag}")
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base, exist_ok=True)
    return base


def git_cmd(cwd, args):
    proc = subprocess.run(
        ["git"] + list(args),
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {args} failed: {proc.stderr}")
    return proc.stdout


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def sha256_file(path):
    return hashlib.sha256(read_bytes(path)).hexdigest()


class TestRewardTimingCore(unittest.TestCase):
    def test_locked_seed_exact_fractions(self):
        runs = R.gen_runs(MASTER_SEED, R.DEFAULTS["runs"])
        res = {}
        for arm in ("pause_now", "bank_only", "bank_manual", "random_open"):
            res[arm] = R.sim_arm(runs, arm, MASTER_SEED, R.DEFAULTS["h_crit"], trace_idx=0)
        res["random_open_b"] = R.sim_arm(
            runs, "random_open", MASTER_SEED, R.DEFAULTS["h_crit"], salt=0x13131313
        )

        self.assertEqual(res["bank_only"]["mid_int"], Fraction(0))
        self.assertEqual(res["pause_now"]["delay"], Fraction(0))
        for arm_res in res.values():
            self.assertEqual(arm_res["earned"], arm_res["spent"] + arm_res["unspent_dead"])

        h1 = res["bank_manual"]["clear"] - res["bank_only"]["clear"]
        h2 = res["bank_manual"]["clear"] - res["random_open"]["clear"]
        h3 = R.gain_per_int(res["bank_manual"], res["bank_only"])

        self.assertEqual(h1, Fraction(43, 150))
        self.assertGreaterEqual(h1, R.H1_BOUND)
        self.assertEqual(h2, Fraction(8, 75))
        self.assertLess(h2, R.H2_BOUND)
        self.assertEqual(h3, Fraction(86, 1257))
        self.assertGreaterEqual(h3, R.H3_BOUND)

        pause_count = sum(1 for ln in res["pause_now"]["trace"] if "pause_now card=" in ln)
        self.assertEqual(pause_count, 38)

    def test_determinism_and_out_guard(self):
        scratch = make_sibling_scratch("det")
        try:
            d1 = os.path.join(scratch, "run1")
            d2 = os.path.join(scratch, "run2")
            cmd_base = [sys.executable, "-I", "-B", os.path.join(H, "reward_timing.py"), "--seed", str(MASTER_SEED), "--demo"]
            p1 = subprocess.run(cmd_base + ["--out", d1], capture_output=True, text=True, check=False)
            p2 = subprocess.run(cmd_base + ["--out", d2], capture_output=True, text=True, check=False)
            self.assertEqual(p1.returncode, 0)
            self.assertEqual(p2.returncode, 0)
            self.assertEqual(p1.stdout, "HEALTHY measured\n")
            self.assertEqual(read_bytes(os.path.join(d1, "results.out")), read_bytes(os.path.join(d2, "results.out")))
            self.assertEqual(read_bytes(os.path.join(d1, "demo.out")), read_bytes(os.path.join(d2, "demo.out")))

            # --out guard checks: tool folder, inside it, above it, non-empty folder
            for bad_out in (H, os.path.join(H, "sub"), os.path.dirname(H), d1):
                pb = subprocess.run(cmd_base + ["--out", bad_out], capture_output=True, text=True, check=False)
                self.assertEqual(pb.returncode, 2)
                self.assertEqual(pb.stdout, "")
                self.assertTrue(pb.stderr.startswith("DENY bad_out:"))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_23_fixtures_match_pinned(self):
        scratch = make_sibling_scratch("fx")
        try:
            out_dir = os.path.join(scratch, "chk")
            proc = subprocess.run(
                [sys.executable, "-I", "-B", os.path.join(H, "check.py"), "--out", out_dir],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertIn("fixtures=23 mismatches=0", proc.stdout)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


class TestCommitOrderAndTamperControls(unittest.TestCase):
    def _build_temp_repo(self, label, with_c2=True):
        scratch = make_sibling_scratch(f"git_{label}")
        repo = os.path.join(scratch, "repo")
        exp_rel = "experiments/2026-12-25/w64-reward-timing-bank-vs-interrupt"
        exp_dir = os.path.join(repo, exp_rel)
        os.makedirs(os.path.join(exp_dir, "fixtures"), exist_ok=True)
        os.makedirs(os.path.join(exp_dir, "pinned"), exist_ok=True)

        git_cmd(repo, ["init"])
        git_cmd(repo, ["config", "user.email", "builder@example.invalid"])
        git_cmd(repo, ["config", "user.name", "Builder"])

        c1_files = list(COC.CORE_C1_FILES)
        for name in sorted(os.listdir(os.path.join(H, "fixtures"))):
            c1_files.append(f"fixtures/{name}")
        for name in sorted(os.listdir(os.path.join(H, "pinned"))):
            c1_files.append(f"pinned/{name}")

        for rel in c1_files:
            shutil.copy2(os.path.join(H, rel), os.path.join(exp_dir, rel))

        git_cmd(repo, ["add", "."])
        git_cmd(repo, ["commit", "-m", "c1: prereg + code + fixtures + tests"])

        if with_c2:
            pins = {rel: sha256_file(os.path.join(exp_dir, rel)) for rel in sorted(c1_files)}
            res_json = {"experiment": "w64-reward-timing-bank-vs-interrupt", "prereg_sha256_pins": pins}
            with open(os.path.join(exp_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(res_json, fh, indent=2, sort_keys=True)
                fh.write("\n")
            for fname, body in (
                ("RESULTS.md", "# Results\n"),
                ("results_main.out", "verdict=HEALTHY\n"),
                ("demo.out", "demo\n"),
                ("audit.out", "audit\n"),
                ("check.out", "fixtures=23 mismatches=0\n"),
                ("README.md", "# W64\n"),
            ):
                with open(os.path.join(exp_dir, fname), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(body)
            all_files = sorted(c1_files + [f for f in COC.RESULT_FILES if f != 'SHA256SUMS'])
            sums_lines = [f"{sha256_file(os.path.join(exp_dir, rel))}  {rel}" for rel in all_files]
            with open(os.path.join(exp_dir, "SHA256SUMS"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write("\n".join(sums_lines) + "\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "c2: results + README + SHA256SUMS"])

        return scratch, repo, exp_dir

    def _check(self, exp_dir):
        return COC.verify_repo(exp_dir)

    def test_positive_c1_pending_exit_3(self):
        scratch, _, exp_dir = self._build_temp_repo("pos_c1", with_c2=False)
        try:
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 3)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_positive_c2_complete_exit_0(self):
        scratch, _, exp_dir = self._build_temp_repo("pos_c2", with_c2=True)
        try:
            code, msg = self._check(exp_dir)
            self.assertEqual(code, 0, msg=msg)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg01_modify_prereg_after_c2(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg01", with_c2=True)
        try:
            with open(os.path.join(exp_dir, "PREREG.md"), "a", encoding="utf-8") as fh:
                fh.write("\n# tamper\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "tamper prereg"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg02_modify_code_after_c2(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg02", with_c2=True)
        try:
            with open(os.path.join(exp_dir, "reward_timing.py"), "a", encoding="utf-8") as fh:
                fh.write("\n# tamper\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "tamper code"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg03_modify_then_revert_prereg_after_c1(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg03", with_c2=True)
        try:
            prereg_path = os.path.join(exp_dir, "PREREG.md")
            orig = read_bytes(prereg_path)
            with open(prereg_path, "ab") as fh:
                fh.write(b"\n# transient tamper\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "transient tamper prereg"])
            with open(prereg_path, "wb") as fh:
                fh.write(orig)
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "revert prereg"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg04_modify_then_revert_code_after_c1(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg04", with_c2=True)
        try:
            code_path = os.path.join(exp_dir, "reward_timing.py")
            orig = read_bytes(code_path)
            with open(code_path, "ab") as fh:
                fh.write(b"\n# transient tamper\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "transient tamper code"])
            with open(code_path, "wb") as fh:
                fh.write(orig)
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "revert code"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg05_delete_results_json_in_commit(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg05", with_c2=True)
        try:
            os.remove(os.path.join(exp_dir, "results.json"))
            git_cmd(repo, ["add", "-A"])
            git_cmd(repo, ["commit", "-m", "delete results.json"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg06_delete_results_md_in_commit(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg06", with_c2=True)
        try:
            os.remove(os.path.join(exp_dir, "RESULTS.md"))
            git_cmd(repo, ["add", "-A"])
            git_cmd(repo, ["commit", "-m", "delete RESULTS.md"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg07_delete_results_on_disk(self):
        scratch, _, exp_dir = self._build_temp_repo("neg07", with_c2=True)
        try:
            os.remove(os.path.join(exp_dir, "RESULTS.md"))
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg08_uncommitted_edit_in_working_tree(self):
        scratch, _, exp_dir = self._build_temp_repo("neg08", with_c2=True)
        try:
            with open(os.path.join(exp_dir, "README.md"), "a", encoding="utf-8") as fh:
                fh.write("\ndirty\n")
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg09_staged_edit_in_index(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg09", with_c2=True)
        try:
            with open(os.path.join(exp_dir, "README.md"), "a", encoding="utf-8") as fh:
                fh.write("\nstaged\n")
            git_cmd(repo, ["add", "."])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_neg10_mismatched_prereg_sha256_pins(self):
        scratch, repo, exp_dir = self._build_temp_repo("neg10", with_c2=True)
        try:
            rj_path = os.path.join(exp_dir, "results.json")
            with open(rj_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            data["prereg_sha256_pins"]["PREREG.md"] = "0" * 64
            with open(rj_path, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(data, fh, indent=2, sort_keys=True)
                fh.write("\n")
            git_cmd(repo, ["add", "."])
            git_cmd(repo, ["commit", "-m", "bad pin"])
            code, _ = self._check(exp_dir)
            self.assertEqual(code, 1)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
