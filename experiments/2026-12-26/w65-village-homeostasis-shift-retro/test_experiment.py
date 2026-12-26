"""Unit and git-tamper test suite for w65-village-homeostasis-shift-retro (stdlib only)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)

import commit_order_check as COC
import homeostasis_retro as R
import run_experiment as RE


def run_py(script_name, argv):
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(H, script_name)] + argv,
        capture_output=True,
        text=True,
    )


def assert_clean_deny(tc, res, expected_code):
    tc.assertEqual(res.returncode, 2, res.stderr)
    tc.assertEqual(res.stdout, "")
    tc.assertNotIn("Traceback", res.stderr)
    lines = res.stderr.splitlines()
    tc.assertEqual(len(lines), 1, res.stderr)
    tc.assertTrue(lines[0].startswith(f"DENY {expected_code}:"), lines[0])


class TestHomeostasisRetro(unittest.TestCase):
    def test_seed_formula_and_locked_values(self):
        expected_seed = int(
            hashlib.sha256(b"w65-2026-12-26/village-homeostasis-shift-retro").hexdigest()[:8],
            16,
        )
        self.assertEqual(R.MASTER_SEED, 1328843133)
        self.assertEqual(R.MASTER_SEED, expected_seed)
        opts = dict(R.DEFAULTS)
        opts["seed"] = R.MASTER_SEED
        opts["demo"] = True
        c = R.compute_retro(opts)
        self.assertTrue(c["sanity"]["S1"])
        self.assertTrue(c["sanity"]["S2"])
        self.assertTrue(c["sanity"]["S3"])
        self.assertEqual(c["sanity"]["S3_day"], 21)
        self.assertEqual(c["hypotheses"]["H1"]["value"], Fraction(143, 150))
        self.assertTrue(c["hypotheses"]["H1"]["held"])
        self.assertEqual(c["hypotheses"]["H2"]["value"], Fraction(4, 15))
        self.assertFalse(c["hypotheses"]["H2"]["held"])
        self.assertEqual(c["hypotheses"]["H3"]["value"], Fraction(39, 100))
        self.assertFalse(c["hypotheses"]["H3"]["held"])
        vils = [vm["village"] for vm in c["village_metrics"]["shifted"]]
        self.assertEqual(vils, ["Naru", "Yeoul", "Batang"])
        self.assertEqual(c["village_metrics"]["shifted"][0]["cusum_post"], Fraction(93, 100))
        self.assertEqual(c["village_metrics"]["shifted"][1]["cusum_post"], Fraction(99, 100))
        self.assertEqual(c["village_metrics"]["shifted"][2]["cusum_post"], Fraction(47, 50))

    def test_determinism_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            d1 = os.path.join(td, "r1")
            d2 = os.path.join(td, "r2")
            r1 = run_py("homeostasis_retro.py", ["--out", d1, "--seed", str(R.MASTER_SEED), "--demo"])
            r2 = run_py("homeostasis_retro.py", ["--out", d2, "--seed", str(R.MASTER_SEED), "--demo"])
            self.assertEqual(r1.returncode, 0)
            self.assertEqual(r2.returncode, 0)
            self.assertEqual(r1.stdout, "HEALTHY measured\n")
            for fn in ("results.out", "demo.out"):
                with open(os.path.join(d1, fn), "rb") as fh1, open(os.path.join(d2, fn), "rb") as fh2:
                    b1, b2 = fh1.read(), fh2.read()
                self.assertEqual(b1, b2)

    def test_exit_codes_healthy_hold_deny(self):
        with tempfile.TemporaryDirectory() as td:
            r0 = run_py("homeostasis_retro.py", ["--out", os.path.join(td, "o0"), "--seed", "1", "--streams", "3"])
            self.assertEqual(r0.returncode, 0)
            self.assertEqual(r0.stdout, "HEALTHY measured\n")
            r1 = run_py("homeostasis_retro.py", ["--out", os.path.join(td, "o1"), "--seed", "1", "--streams", "3", "--oracle", "unmeasured"])
            self.assertEqual(r1.returncode, 1)
            self.assertEqual(r1.stdout, "HOLD oracle_unmeasured\n")
            r2 = run_py("homeostasis_retro.py", ["--out", os.path.join(td, "o2"), "--seed", "1", "--oracle", "unknown"])
            assert_clean_deny(self, r2, "bad_enum")

    def test_all_25_fixtures_match(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = os.path.join(td, "chk")
            res = run_py("check.py", ["--out", out_dir])
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("fixtures=25 mismatches=0", res.stdout)
            self.assertNotIn("Traceback", res.stderr)

    def test_d2_existing_empty_out_dir_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            empty1 = os.path.join(td, "empty_main")
            empty2 = os.path.join(td, "empty_chk")
            os.makedirs(empty1)
            os.makedirs(empty2)
            r1 = run_py("homeostasis_retro.py", ["--out", empty1, "--seed", "1", "--streams", "3"])
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertTrue(os.path.isfile(os.path.join(empty1, "results.out")))
            r2 = run_py("check.py", ["--out", empty2])
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertTrue(os.path.isfile(os.path.join(empty2, "check.out")))

    def test_d2_out_guard_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            non_empty = os.path.join(td, "nonempty")
            os.makedirs(non_empty)
            with open(os.path.join(non_empty, "x.txt"), "w", encoding="ascii") as fh:
                fh.write("x")
            reg_file = os.path.join(td, "plain.txt")
            with open(reg_file, "w", encoding="ascii") as fh:
                fh.write("x")
            bad_targets = [non_empty, reg_file, H, os.path.join(H, "sub_bad"), os.path.dirname(H)]
            for target in bad_targets:
                r_main = run_py("homeostasis_retro.py", ["--out", target, "--seed", "1", "--streams", "3"])
                assert_clean_deny(self, r_main, "bad_out")
                r_chk = run_py("check.py", ["--out", target])
                assert_clean_deny(self, r_chk, "bad_out")
                r_aud = run_py("audit.py", ["--out", target])
                assert_clean_deny(self, r_aud, "bad_out")

    def test_d3_symlink_out_clean_deny_no_traceback(self):
        with tempfile.TemporaryDirectory() as td:
            real_empty = os.path.join(td, "real_empty")
            os.makedirs(real_empty)
            link_empty = os.path.join(td, "link_empty")
            link_script = os.path.join(td, "link_script")
            link_dangling = os.path.join(td, "link_dangling")
            os.symlink(real_empty, link_empty)
            os.symlink(H, link_script)
            os.symlink(os.path.join(td, "missing_target"), link_dangling)
            for target in (link_empty, link_script, link_dangling):
                r_main = run_py("homeostasis_retro.py", ["--out", target, "--seed", "1", "--streams", "3"])
                assert_clean_deny(self, r_main, "bad_out")
                r_chk = run_py("check.py", ["--out", target])
                assert_clean_deny(self, r_chk, "bad_out")
                r_aud = run_py("audit.py", ["--out", target])
                assert_clean_deny(self, r_aud, "bad_out")

    def test_render_locked_artifacts_pins_prereg(self):
        with open(os.path.join(H, "PREREG.md"), "rb") as fh:
            prereg_bytes = fh.read()
        arts = RE.render_locked_artifacts(prereg_bytes)
        data = json.loads(arts["results.json"].decode("utf-8"))
        self.assertEqual(data["master_seed"], 1328843133)
        self.assertEqual(
            data["prereg_sha256_pins"]["PREREG.md"],
            hashlib.sha256(prereg_bytes).hexdigest(),
        )
        self.assertEqual(data["live_village_telemetry"], "UNVERIFIED")
        self.assertEqual(data["data_provenance"], "synthetic_bernoulli")
        self.assertEqual(data["hypotheses"]["H1"]["verdict"], "HELD")
        self.assertEqual(data["hypotheses"]["H2"]["verdict"], "FAILED")
        self.assertEqual(data["hypotheses"]["H3"]["verdict"], "FAILED")

    def test_f3_run_experiment_out_guard(self):
        with tempfile.TemporaryDirectory() as td:
            new_dir = os.path.join(td, "new_out")
            r_new = run_py("run_experiment.py", ["--out", new_dir])
            self.assertEqual(r_new.returncode, 0, r_new.stderr)
            self.assertTrue(os.path.isfile(os.path.join(new_dir, "results.json")))
            empty_dir = os.path.join(td, "empty_out")
            os.makedirs(empty_dir)
            r_empty = run_py("run_experiment.py", ["--out", empty_dir])
            self.assertEqual(r_empty.returncode, 0, r_empty.stderr)
            self.assertTrue(os.path.isfile(os.path.join(empty_dir, "RESULTS.md")))
            non_empty = os.path.join(td, "nonempty")
            os.makedirs(non_empty)
            with open(os.path.join(non_empty, "a.txt"), "w", encoding="ascii") as fh:
                fh.write("a")
            reg_file = os.path.join(td, "f.txt")
            with open(reg_file, "w", encoding="ascii") as fh:
                fh.write("a")
            real_empty = os.path.join(td, "real_empty")
            os.makedirs(real_empty)
            link_empty = os.path.join(td, "link_empty")
            link_script = os.path.join(td, "link_script")
            link_dangling = os.path.join(td, "link_dangling")
            os.symlink(real_empty, link_empty)
            os.symlink(H, link_script)
            os.symlink(os.path.join(td, "missing"), link_dangling)
            bad_targets = [non_empty, reg_file, H, os.path.join(H, "sub_bad"), os.path.dirname(H), link_empty, link_script, link_dangling]
            for target in bad_targets:
                res = run_py("run_experiment.py", ["--out", target])
                assert_clean_deny(self, res, "bad_out")


class TestCommitOrderTamperControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        audit_p = os.path.join(H, "audit.out")
        if os.path.isfile(audit_p):
            with open(audit_p, "rb") as fh:
                cls._audit_bytes = fh.read()
        else:
            cls._audit_bytes = RE.render_audit_bytes()

    def _git(self, repo, args):
        r = subprocess.run(
            ["git", "-C", repo] + args,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def _write_sums(self, exp_dir):
        entries = []
        for root, dirs, files in os.walk(exp_dir):
            dirs.sort()
            for fn in sorted(files):
                if fn == "SHA256SUMS":
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, exp_dir).replace(os.sep, '/')
                with open(full, "rb") as fh:
                    digest = hashlib.sha256(fh.read()).hexdigest()
                entries.append(f"{digest}  {rel}")
        entries.sort(key=lambda line: line.split('  ', 1)[1])
        with open(os.path.join(exp_dir, "SHA256SUMS"), "w", encoding="ascii", newline="\n") as fh:
            fh.write("\n".join(entries) + "\n")

    def _build_repo(self, td, include_c2=True):
        repo = os.path.join(td, "repo")
        exp_dir = os.path.join(repo, COC.EXP_REL)
        day_readme = os.path.join(repo, COC.DAY_README_REL)
        os.makedirs(os.path.dirname(day_readme), exist_ok=True)
        self._git(repo, ["init"])
        self._git(repo, ["config", "user.email", "test@example.com"])
        self._git(repo, ["config", "user.name", "Test User"])
        with open(day_readme, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# experiments/2026-12-26\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n| [mb-recheck-pressure-switch](mb-recheck-pressure-switch/) | [arXiv 2612.40612](https://arxiv.org/abs/2612.40612) | Existing row. |\n\nDo not merge experiment PRs without Ork review.\n")
        self._git(repo, ["add", "."])
        self._git(repo, ["commit", "-m", "base"])

        # Commit 1: PREREG + code + fixtures + pinned
        os.makedirs(os.path.join(exp_dir, "fixtures"), exist_ok=True)
        os.makedirs(os.path.join(exp_dir, "pinned"), exist_ok=True)
        for fn in COC.C1_STATIC:
            shutil.copy2(os.path.join(H, fn), os.path.join(exp_dir, fn))
        for sub in ("fixtures", "pinned"):
            src_sub = os.path.join(H, sub)
            for fn in sorted(os.listdir(src_sub)):
                shutil.copy2(os.path.join(src_sub, fn), os.path.join(exp_dir, sub, fn))
        self._git(repo, ["add", "."])
        self._git(repo, ["commit", "-m", "c1: prereg and code"])

        if not include_c2:
            return repo, exp_dir, day_readme

        # Commit 2: locked-seed results + audit.out + READMEs + SHA256SUMS
        with open(os.path.join(exp_dir, "PREREG.md"), "rb") as fh:
            prereg_bytes = fh.read()
        for rel, blob in RE.render_locked_artifacts(prereg_bytes).items():
            with open(os.path.join(exp_dir, rel), "wb") as fh:
                fh.write(blob)
        with open(os.path.join(exp_dir, "audit.out"), "wb") as fh:
            fh.write(self._audit_bytes)
        with open(os.path.join(exp_dir, "README.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# w65-village-homeostasis-shift-retro\n")
        with open(day_readme, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# experiments/2026-12-26\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n| [mb-recheck-pressure-switch](mb-recheck-pressure-switch/) | [arXiv 2612.40612](https://arxiv.org/abs/2612.40612) | Existing row. |\n| [w65-village-homeostasis-shift-retro](w65-village-homeostasis-shift-retro/) | Synthetic | Locked run. |\n\nDo not merge experiment PRs without Ork review.\n")
        self._write_sums(exp_dir)
        self._git(repo, ["add", "."])
        self._git(repo, ["commit", "-m", "c2: locked results"])
        return repo, exp_dir, day_readme

    def _check(self, repo):
        return run_py("commit_order_check.py", ["--repo", repo])

    def test_git_c1_returns_3_and_c2_returns_0(self):
        with tempfile.TemporaryDirectory() as td:
            repo, _, _ = self._build_repo(td, include_c2=False)
            self.assertEqual(self._check(repo).returncode, 3)
        with tempfile.TemporaryDirectory() as td:
            repo, _, _ = self._build_repo(td, include_c2=True)
            r = self._check(repo)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_tamper_modify_prereg_after_c1(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "PREREG.md"), "a", encoding="utf-8") as fh:
                fh.write("\nextra\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper prereg"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_modify_code_after_c1(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "homeostasis_retro.py"), "a", encoding="utf-8") as fh:
                fh.write("\n# comment\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper code"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_modify_then_revert_prereg(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            p = os.path.join(exp_dir, "PREREG.md")
            with open(p, "rb") as fh:
                orig = fh.read()
            with open(p, "wb") as fh:
                fh.write(orig + b"\nedit\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "edit prereg"])
            with open(p, "wb") as fh:
                fh.write(orig)
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "revert prereg"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_modify_then_revert_code(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            p = os.path.join(exp_dir, "homeostasis_retro.py")
            with open(p, "rb") as fh:
                orig = fh.read()
            with open(p, "wb") as fh:
                fh.write(orig + b"\n# edit\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "edit code"])
            with open(p, "wb") as fh:
                fh.write(orig)
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "revert code"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_results_md_without_sums_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "RESULTS.md"), "a", encoding="utf-8") as fh:
                fh.write("\nforged note\n")
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper RESULTS.md"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_results_md_with_sums_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "RESULTS.md"), "a", encoding="utf-8") as fh:
                fh.write("\nforged note\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper RESULTS.md with sums"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_flip_h2_in_results_json_with_sums_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            jp = os.path.join(exp_dir, "results.json")
            with open(jp, "r", encoding="utf-8") as fh:
                data = json.loads(fh.read())
            data["hypotheses"]["H2"]["verdict"] = "HELD"
            with open(jp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(data, indent=2) + "\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "flip H2 verdict"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_results_main_out_with_sums_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            rp = os.path.join(exp_dir, "results_main.out")
            with open(rp, "r", encoding="ascii") as fh:
                txt = fh.read().replace("FAILED", "HELD")
            with open(rp, "w", encoding="ascii", newline="\n") as fh:
                fh.write(txt)
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper results_main.out"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_delete_sha256sums(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            os.remove(os.path.join(exp_dir, "SHA256SUMS"))
            self._git(repo, ["add", "-A"])
            self._git(repo, ["commit", "-m", "delete SHA256SUMS"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_delete_results_json(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            os.remove(os.path.join(exp_dir, "results.json"))
            self._write_sums(exp_dir)
            self._git(repo, ["add", "-A"])
            self._git(repo, ["commit", "-m", "delete results.json"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_delete_results_md(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            os.remove(os.path.join(exp_dir, "RESULTS.md"))
            self._write_sums(exp_dir)
            self._git(repo, ["add", "-A"])
            self._git(repo, ["commit", "-m", "delete RESULTS.md"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_delete_experiment_readme(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            os.remove(os.path.join(exp_dir, "README.md"))
            self._write_sums(exp_dir)
            self._git(repo, ["add", "-A"])
            self._git(repo, ["commit", "-m", "delete experiment README"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_delete_day_readme(self):
        with tempfile.TemporaryDirectory() as td:
            repo, _, day_readme = self._build_repo(td, include_c2=True)
            os.remove(day_readme)
            self._git(repo, ["add", "-A"])
            self._git(repo, ["commit", "-m", "delete day README"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_uncommitted_worktree_edit(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "README.md"), "a", encoding="utf-8") as fh:
                fh.write("\ndirty\n")
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_staged_index_edit(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "README.md"), "a", encoding="utf-8") as fh:
                fh.write("\nstaged\n")
            self._git(repo, ["add", "."])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_tamper_audit_out_with_sums_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            ap = os.path.join(exp_dir, "audit.out")
            with open(ap, "r", encoding="ascii") as fh:
                txt = fh.read().replace("211/400", "400/400")
            with open(ap, "w", encoding="ascii", newline="\n") as fh:
                fh.write(txt)
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "tamper audit.out with sums"])
            self.assertEqual(self._check(repo).returncode, 1)

    def test_git_4commit_c3_returns_3_and_c4_returns_0(self):
        with tempfile.TemporaryDirectory() as td:
            repo, exp_dir, _ = self._build_repo(td, include_c2=True)
            with open(os.path.join(exp_dir, "test_experiment.py"), "a", encoding="utf-8") as fh:
                fh.write("\n# v2 harness revision\n")
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "c3: harness revision"])
            self.assertEqual(self._check(repo).returncode, 3)
            with open(os.path.join(exp_dir, "README.md"), "a", encoding="utf-8") as fh:
                fh.write("\nv2 note\n")
            self._write_sums(exp_dir)
            self._git(repo, ["add", "."])
            self._git(repo, ["commit", "-m", "c4: refresh SHA256SUMS and README"])
            r = self._check(repo)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
