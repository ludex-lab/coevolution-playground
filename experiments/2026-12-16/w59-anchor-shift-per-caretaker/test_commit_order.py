"""Tests for commit_order_check.py (W59 D05). Each scenario builds a scratch git repo inside a
./run.* temp dir under this folder and removes it afterwards. Run: python3 -B -m unittest -v"""
import os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
REL = "experiments/2026-12-16/w59-anchor-shift-per-caretaker"
PREREG = ["H1-PREREG-v2.md", "h1_prereg_v2_stamp.txt", "H1-PREREG.md", "prototype_h1_prereg_stamp.txt", "h1.py", "anchor.py"]
CODE = ["check.py", "mutants.py", "commit_order_check.py", "test_anchor.py", "run_tests.sh"]
RESULTS = ["prototype_h1.out", "h1_rerun_v2.out", "check.out", "mutants.out", "README.md"]

def git(repo, *a):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@local",
                           "-c", "commit.gpgsign=false"] + list(a), capture_output=True, text=True)

class Scenario:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="run.d05.", dir=H)
        self.dir = os.path.join(self.root, REL)
        os.makedirs(self.dir)
        git(self.root, "init", "-q")
        with open(os.path.join(self.root, "base.txt"), "w") as fh: fh.write("base\n")
        self.commit("base")

    def put(self, name, text=None, src=None):
        dst = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if src is not None: shutil.copyfile(os.path.join(H, src), dst)
        else:
            with open(dst, "w") as fh: fh.write(text)

    def copy_real(self, names):
        for n in names:
            if os.path.exists(os.path.join(H, n)): self.put(n, src=n)

    def commit(self, msg):
        git(self.root, "add", "-A"); git(self.root, "commit", "-q", "-m", msg)

    def check(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(self.dir, "commit_order_check.py")],
                           cwd=self.dir, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def close(self): shutil.rmtree(self.root, ignore_errors=True)

    def prereg_commit(self, prereg_text=None):
        self.copy_real(PREREG + CODE)
        if prereg_text is not None: self.put("H1-PREREG-v2.md", prereg_text)
        self.commit("prereg and code")

    def results_commit(self, edit=None):
        self.copy_real(RESULTS)
        if edit: edit(self)
        self.commit("results")

class CommitOrderTests(unittest.TestCase):
    def setUp(self): self.s = Scenario()
    def tearDown(self): self.s.close()

    def real_prereg(self):
        with open(os.path.join(H, "H1-PREREG-v2.md"), encoding="utf-8") as fh: return fh.read()

    def test_normal_two_commits_ok(self):
        self.s.prereg_commit(); self.s.results_commit()
        rc, out = self.s.check()
        self.assertEqual(rc, 0, out); self.assertIn("D05 commit-order OK", out)

    def test_later_fix_commit_without_pinned_change_ok(self):
        self.s.prereg_commit(); self.s.results_commit()
        self.s.put("README.md", src="README.md"); 
        with open(os.path.join(self.s.dir, "README.md"), "a") as fh: fh.write("\nwording note\n")
        self.s.commit("wording fix")
        rc, out = self.s.check()
        self.assertEqual(rc, 0, out)

    def test_evasion_empty_placeholder_prereg_rc1(self):
        self.s.prereg_commit(prereg_text="")
        real = self.real_prereg()
        self.s.results_commit(edit=lambda s: s.put("H1-PREREG-v2.md", real))
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("H1-PREREG-v2.md content differs", out)

    def test_evasion_threshold_changed_in_results_commit_rc1(self):
        real = self.real_prereg()
        self.assertIn("detection_bound: 9/10", real)
        self.s.prereg_commit(prereg_text=real.replace("detection_bound: 9/10", "detection_bound: 4/5"))
        self.s.results_commit(edit=lambda s: s.put("H1-PREREG-v2.md", real))
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("H1-PREREG-v2.md content differs", out)

    def test_stamp_changed_after_prereg_rc1(self):
        self.s.prereg_commit(); self.s.results_commit()
        with open(os.path.join(self.s.dir, "h1_prereg_v2_stamp.txt"), "a") as fh: fh.write("extra\n")
        self.s.commit("stamp edit")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("h1_prereg_v2_stamp.txt content differs", out)

    def test_prereg_changed_and_reverted_later_rc1(self):
        real = self.real_prereg()
        self.s.prereg_commit()
        self.s.results_commit(edit=lambda s: s.put("H1-PREREG-v2.md", real + "\nnote\n"))
        self.s.put("H1-PREREG-v2.md", real); self.s.commit("revert prereg")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out)

    def test_single_commit_rc1(self):
        self.s.copy_real(PREREG + CODE + RESULTS); self.s.commit("all at once")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out)

    def test_results_before_prereg_rc1(self):
        self.s.copy_real(RESULTS); self.s.commit("results first")
        self.s.copy_real(PREREG + CODE); self.s.commit("prereg later")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out)

    def test_changed_code_rc1(self):
        self.s.prereg_commit(); self.s.results_commit()
        with open(os.path.join(self.s.dir, "anchor.py"), "a") as fh: fh.write("\n# changed\n")
        self.s.commit("code change")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("anchor.py content differs", out)

    def test_outside_git_undecidable_rc4(self):
        d = tempfile.mkdtemp(prefix="run.d05.", dir=H)
        try:
            env = dict(os.environ, GIT_CEILING_DIRECTORIES=H)
            shutil.copyfile(os.path.join(H, "commit_order_check.py"), os.path.join(d, "commit_order_check.py"))
            r = subprocess.run([sys.executable, "-B", "commit_order_check.py"], cwd=d, capture_output=True, text=True, env=env)
            if r.returncode == 4: self.assertIn("UNDECIDABLE", r.stdout)
            else: self.skipTest("temp dir is inside a git work tree")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class PathAndHeaderTests(unittest.TestCase):
    """Path rule (expected-path list), rerun header rule, and the real-history shape."""
    def setUp(self): self.s = Scenario()
    def tearDown(self): self.s.close()

    def base_history(self):
        self.s.prereg_commit(); self.s.results_commit()

    def add_and_check(self, name, text="x\n"):
        self.base_history()
        self.s.put(name, text); self.s.commit("add " + name)
        return self.s.check()

    def test_added_random_py_rc1(self):
        rc, out = self.add_and_check("random.py", "def random():\n    return 0\n")
        self.assertEqual(rc, 1, out); self.assertIn("path random.py", out)

    def test_added_pth_file_rc1(self):
        rc, out = self.add_and_check("extra.pth", ".\n")
        self.assertEqual(rc, 1, out); self.assertIn("path extra.pth", out)

    def test_added_non_listed_py_rc1(self):
        rc, out = self.add_and_check("helper_extra.py", "X = 1\n")
        self.assertEqual(rc, 1, out); self.assertIn("path helper_extra.py", out)

    def test_added_package_dir_rc1(self):
        rc, out = self.add_and_check("random/__init__.py", "\n")
        self.assertEqual(rc, 1, out); self.assertIn("path random/__init__.py", out)

    def test_added_second_prereg_rc1(self):
        rc, out = self.add_and_check("H1-PREREG-v2b.md", "detection_bound: 4/5\n")
        self.assertEqual(rc, 1, out); self.assertIn("path H1-PREREG-v2b.md", out)

    def test_case_only_variant_of_pinned_path_rc1(self):
        rc, out = self.add_and_check("h1-prereg-v2.md", "x\n")
        self.assertEqual(rc, 1, out); self.assertIn("case-only variant", out)

    def test_case_only_variant_of_listed_path_rc1(self):
        rc, out = self.add_and_check("readme.md", "x\n")
        if not os.path.exists(os.path.join(self.s.dir, "readme.md")) or os.path.samefile(os.path.join(self.s.dir, "readme.md"), os.path.join(self.s.dir, "README.md")):
            self.skipTest("case-insensitive filesystem")
        self.assertEqual(rc, 1, out); self.assertIn("case-only variant", out)

    def test_unlisted_path_added_then_removed_rc1(self):
        self.base_history()
        self.s.put("random.py", "\n"); self.s.commit("add random")
        os.remove(os.path.join(self.s.dir, "random.py")); self.s.commit("remove random")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("path random.py", out)

    def rerun_with(self, prereg_name, stamp_name, edit):
        d = tempfile.mkdtemp(prefix="run.d05.", dir=H)
        try:
            for n in ("h1.py", "anchor.py", "H1-PREREG-v2.md"): shutil.copyfile(os.path.join(H, n), os.path.join(d, n))
            with open(os.path.join(H, "H1-PREREG-v2.md"), encoding="utf-8") as fh: text = fh.read()
            text = edit(text)
            with open(os.path.join(d, prereg_name), "w", encoding="utf-8") as fh: fh.write(text)
            import hashlib
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            with open(os.path.join(d, stamp_name), "w", encoding="utf-8") as fh: fh.write(f"{prereg_name} sha256 {digest}\n")
            r = subprocess.run([sys.executable, "-B", "h1.py", "--out", os.path.join(d, "out"), "--prereg", prereg_name, "--stamp", stamp_name],
                               cwd=d, capture_output=True, text=True, env=dict(os.environ, PYTHONSAFEPATH="1"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(d, "out", "h1_rerun_v2.out"), "rb") as fh: return fh.read()
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_rerun_with_non_pinned_prereg_rc1(self):
        self.base_history()
        data = self.rerun_with("H1-PREREG-v2b.md", "h1_prereg_v2b_stamp.txt",
                               lambda t: t.replace("detection_bound: 9/10", "detection_bound: 4/5"))
        self.assertIn(b"prereg: read H1-PREREG-v2b.md", data)
        with open(os.path.join(self.s.dir, "h1_rerun_v2.out"), "wb") as fh: fh.write(data)
        self.s.commit("rerun output from another prereg")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("h1_rerun_v2.out line 1", out)

    def test_rerun_header_code_hash_changed_rc1(self):
        self.base_history()
        p = os.path.join(self.s.dir, "h1_rerun_v2.out")
        with open(p, encoding="utf-8") as fh: lines = fh.read().split("\n")
        lines[1] = lines[1].replace("anchor.py sha256=", "anchor.py sha256=0", 1)
        with open(p, "w", encoding="utf-8") as fh: fh.write("\n".join(lines))
        self.s.commit("edited header")
        rc, out = self.s.check()
        self.assertEqual(rc, 1, out); self.assertIn("h1_rerun_v2.out line 2", out)

    def test_real_history_shape_four_commits_rc0(self):
        # commit 1: every file of the prereg commit; commit 2: results; commits 3 and 4: fixes touching only listed paths or prereg-commit paths
        skip = set(RESULTS) | {"test_commit_order.py"}
        for dp, dn, fn in os.walk(H):
            rel = os.path.relpath(dp, H)
            if os.path.basename(dp).startswith("run."): continue
            for f in fn:
                r = f if rel == "." else os.path.join(rel, f)
                if r in skip or f.endswith(".pyc"): continue
                os.makedirs(os.path.dirname(os.path.join(self.s.dir, r)) or self.s.dir, exist_ok=True)
                shutil.copyfile(os.path.join(dp, f), os.path.join(self.s.dir, r))
        self.s.commit("prereg and code")
        self.s.copy_real(RESULTS); self.s.commit("results")
        self.s.put("test_commit_order.py", src="test_commit_order.py")
        with open(os.path.join(self.s.dir, "README.md"), "a") as fh: fh.write("\nfix note 1\n")
        self.s.commit("fix 1")
        with open(os.path.join(self.s.dir, "README.md"), "a") as fh: fh.write("fix note 2\n")
        with open(os.path.join(self.s.dir, "commit_order_check.py"), "a") as fh: fh.write("\n# fix note\n")
        self.s.commit("fix 2")
        rc, out = self.s.check()
        self.assertEqual(rc, 0, out); self.assertIn("D05 commit-order OK", out)

if __name__ == "__main__":
    unittest.main()
