"""Tests for commit_order_check.py on scratch git histories built in a fresh folder (stdlib only)."""
import os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "experiments/2026-12-17/mb-placebo-paired-influence"
PREREG = ["PREREG.md", "SEEDS.json", "generate.py", "score.py", "check.py"]
AFTER = ["observations.jsonl", "hidden_table.json", "estimates.json", "results.json", "check.out",
         "README.md", "SHA256SUMS", "commit_order_check.py", "test_commit_order.py", "test_toy.py"]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1",
           GIT_AUTHOR_NAME="toy", GIT_AUTHOR_EMAIL="toy@example.invalid",
           GIT_COMMITTER_NAME="toy", GIT_COMMITTER_EMAIL="toy@example.invalid")

def git(repo, *a):
    r = subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, env=ENV)
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()

class Scratch:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="run.", dir=os.getcwd())
        self.repo = os.path.join(self.root, "repo")
        self.dir = os.path.join(self.repo, FOLDER)
        os.makedirs(self.dir)
        git(self.repo, "init", "-q")
        os.makedirs(os.path.join(self.repo, "experiments", "2026-12-17"), exist_ok=True)
        with open(os.path.join(self.repo, "experiments", "base.txt"), "w") as fh:
            fh.write("base\n")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", "base")
    def add(self, names, src=HERE):
        for n in names:
            dst = os.path.join(self.dir, n)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(src, n), dst)
    def write(self, name, text):
        dst = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(text)
    def commit(self, msg):
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", msg)
    def check(self):
        return subprocess.run([sys.executable, "-B", os.path.join(self.dir, "commit_order_check.py")],
                              capture_output=True, text=True, cwd=self.dir, env=ENV)
    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

def real_shape():
    s = Scratch()
    s.add(PREREG); s.commit("prereg")
    s.add(AFTER); s.commit("results")
    return s

class TestCommitOrder(unittest.TestCase):
    def run_case(self, build):
        s = build()
        try:
            return s.check()
        finally:
            s.close()

    def test_real_two_commit_shape_returns_0(self):
        r = self.run_case(real_shape)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("commit-order OK", r.stdout)

    def test_circumvent_single_commit_returns_1(self):
        def b():
            s = Scratch(); s.add(PREREG + AFTER); s.commit("all at once"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_results_before_prereg_returns_1(self):
        def b():
            s = Scratch(); s.add(AFTER); s.commit("results first"); s.add(PREREG); s.commit("prereg later"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_prereg_changed_after_returns_1(self):
        def b():
            s = real_shape()
            with open(os.path.join(s.dir, "SEEDS.json"), "a") as fh:
                fh.write(" ")
            s.commit("touch seeds"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("SEEDS.json content differs", r.stdout)

    def test_circumvent_prereg_changed_and_restored_returns_1(self):
        def b():
            s = real_shape()
            with open(os.path.join(s.dir, "score.py")) as fh:
                orig = fh.read()
            s.write("score.py", orig + "\n# edited\n"); s.commit("edit scorer")
            s.write("score.py", orig); s.commit("restore scorer"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_unlisted_path_returns_1(self):
        def b():
            s = real_shape(); s.write("extra_notes.txt", "x\n"); s.commit("extra"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_unlisted_path_added_then_removed_returns_1(self):
        def b():
            s = real_shape(); s.write("random.py", "x = 1\n"); s.commit("add random.py")
            os.remove(os.path.join(s.dir, "random.py")); s.commit("remove random.py"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_case_variant_returns_1(self):
        def b():
            s = real_shape(); s.write("Results.json", "{}\n"); s.commit("case variant"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("case-only variant", r.stdout)

    def test_circumvent_new_subfolder_file_returns_1(self):
        def b():
            s = real_shape(); s.write("helpers/util.pth", "x\n"); s.commit("subfolder"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_circumvent_prereg_split_across_commits_returns_1(self):
        def b():
            s = Scratch(); s.add(["PREREG.md", "SEEDS.json"]); s.commit("part")
            s.add(["generate.py", "score.py", "check.py"]); s.commit("rest")
            s.add(AFTER); s.commit("results"); return s
        r = self.run_case(b)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_no_git_history_returns_4(self):
        d = tempfile.mkdtemp(prefix="run.", dir=os.getcwd())
        try:
            shutil.copy2(os.path.join(HERE, "commit_order_check.py"), d)
            env = dict(ENV, GIT_CEILING_DIRECTORIES=os.path.dirname(d))
            r = subprocess.run([sys.executable, "-B", "commit_order_check.py"], capture_output=True, text=True, cwd=d, env=env)
            self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        finally:
            shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
