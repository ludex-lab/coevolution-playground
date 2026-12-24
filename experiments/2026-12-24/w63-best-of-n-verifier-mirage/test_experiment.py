"""Tests for w63-best-of-n-verifier-mirage (stdlib unittest, no network, no wall clock).

Run from this folder in any of these ways:
  python3 -B -m unittest test_experiment
  python3 -I -B -m unittest discover -s . -p 'test_experiment.py'
  python3 -I -B test_experiment.py
Scratch folders are made with tempfile outside this experiment folder and removed afterwards. They go
under W63_SCRATCH when that variable is set, else under /dev/shm when it is writable, else under the
system temp folder.
"""
import hashlib
import os
import shutil as cpmod
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
PY = sys.executable
RUN_SEED = 3622630203
SEED_LABEL = "w63-2026-12-24/best-of-n-verifier-mirage/v3"


def scratch_root():
    root = os.environ.get("W63_SCRATCH")
    if root and os.path.isdir(root) and os.access(root, os.W_OK):
        return root
    shm = "/dev" + "/shm"
    if os.path.isdir(shm) and os.access(shm, os.W_OK):
        return shm
    return None


def tool(name, *args, cwd=None):
    return subprocess.run([PY, "-I", "-B", os.path.join(HERE, name)] + list(args),
                          capture_output=True, cwd=cwd or HERE)


class Scratch(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.mkdtemp(prefix="w63_", dir=scratch_root())

    def tearDown(self):
        cpmod.rmtree(self.scratch, ignore_errors=True)

    def out(self, name):
        return os.path.join(self.scratch, name)


class TestSeedAndDeterminism(Scratch):
    def test_run_seed_derivation(self):
        got = int(hashlib.sha256(SEED_LABEL.encode("ascii")).hexdigest()[:8], 16)
        self.assertEqual(got, RUN_SEED)
        with open(os.path.join(HERE, "PREREG.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(str(RUN_SEED), text)
        self.assertIn(SEED_LABEL, text)

    def test_same_seed_same_output(self):
        a = tool("best_of_n.py", "--out", self.out("a"), "--seed", str(RUN_SEED))
        b = tool("best_of_n.py", "--out", self.out("b"), "--seed", str(RUN_SEED))
        self.assertEqual((a.returncode, a.stdout), (0, b"HEALTHY measured\n"))
        self.assertEqual(b.returncode, 0)
        with open(self.out("a") + "/results.out", "rb") as fa, open(self.out("b") + "/results.out", "rb") as fb:
            self.assertEqual(fa.read(), fb.read())

    def test_nofa_official_equals_oracle(self):
        r = tool("best_of_n.py", "--out", self.out("n"), "--seed", "11")
        self.assertEqual(r.returncode, 0)
        with open(self.out("n") + "/results.out", encoding="ascii") as fh:
            lines = [l for l in fh.read().splitlines() if l.startswith("nofa_null n=")]
        self.assertEqual(len(lines), 6)
        for l in lines:
            parts = dict(tok.split("=", 1) for tok in l.split()[1:] if "=" in tok)
            self.assertEqual(parts["official"], parts["oracle"], l)


class TestArmsAndSelection(unittest.TestCase):
    def test_best_of_n_returns_first_accepted(self):
        import best_of_n as B
        row = [(False, False), (True, False), (False, True), (True, True)]
        self.assertIsNone(B.selected(row, 2))
        self.assertEqual(B.selected(row, 4), (False, True))

    def test_oracle_counts_returned_attempt_only(self):
        import best_of_n as B
        from fractions import Fraction
        data = [[(False, True), (True, True)] + [(True, True)] * 30]
        r = B.rates(data)
        self.assertEqual(r[-1][1], Fraction(1))
        self.assertEqual(r[-1][2], Fraction(0))

    def test_village_split_fixed_order(self):
        import best_of_n as B
        self.assertEqual(B.VILLAGES, ("Naru", "Yeoul", "Batang"))
        self.assertEqual(B.BUDGETS, (1, 2, 4, 8, 16, 32))


class TestFixtures(Scratch):
    def test_48_fixtures_match_pinned(self):
        r = tool("check_fixtures.py", "--out", self.out("c"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(b"fixtures=48 mismatches=0", r.stdout)
        names = [f for f in os.listdir(os.path.join(HERE, "fixtures")) if f.endswith(".args")]
        self.assertEqual(len(names), 48)

    def test_pinned_count(self):
        names = [f for f in os.listdir(os.path.join(HERE, "pinned")) if f.endswith(".out")]
        self.assertEqual(len(names), 48)


class TestMutants(Scratch):
    def test_22_mutants_killed(self):
        r = tool("mutants.py", "--out", self.out("u"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(b"killed=22/22", r.stdout)


class TestOutGuard(Scratch):
    def test_out_inside_tool_folder_denied(self):
        r = tool("best_of_n.py", "--out", os.path.join(HERE, "w63_probe_inside"), "--seed", "7")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, b"")
        self.assertTrue(r.stderr.startswith(b"DENY bad_out:"))
        self.assertFalse(os.path.exists(os.path.join(HERE, "w63_probe_inside")))

    def test_out_above_tool_folder_denied(self):
        r = tool("best_of_n.py", "--out", os.path.dirname(HERE), "--seed", "7")
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr.startswith(b"DENY bad_out:"))

    def test_non_empty_out_denied(self):
        d = self.out("full")
        os.makedirs(d)
        with open(os.path.join(d, "x"), "w") as fh:
            fh.write("x")
        r = tool("best_of_n.py", "--out", d, "--seed", "7")
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr.startswith(b"DENY bad_out:"))

    def test_deny_has_one_stderr_line_no_traceback(self):
        r = tool("best_of_n.py", "--out", self.out("d"), "--seed", "x")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, b"")
        self.assertEqual(len(r.stderr.splitlines()), 1)
        self.assertNotIn(b"Traceback", r.stderr)


class TestVerdictContract(Scratch):
    def run_case(self, name, *args):
        return tool("best_of_n.py", "--out", self.out(name), *args)

    def test_unmeasured_hold_exit_1(self):
        r = self.run_case("e1", "--seed", "7", "--oracle", "unmeasured")
        self.assertEqual((r.returncode, r.stdout), (1, b"HOLD oracle_unmeasured\n"))

    def test_expired_escalate_exit_1(self):
        r = self.run_case("e4", "--seed", "7", "--as-of", "5", "--expiry", "4", "--on-expiry", "ESCALATE")
        self.assertEqual((r.returncode, r.stdout), (1, b"ESCALATE expired\n"))

    def test_equal_not_expired_exit_0(self):
        r = self.run_case("e5", "--seed", "7", "--as-of", "4", "--expiry", "4", "--on-expiry", "ESCALATE")
        self.assertEqual((r.returncode, r.stdout), (0, b"HEALTHY measured\n"))


def git(repo, *args):
    env = dict(os.environ)
    env.update({"GIT_AUTHOR_NAME": "w63", "GIT_AUTHOR_EMAIL": "w63@example.invalid",
                "GIT_COMMITTER_NAME": "w63", "GIT_COMMITTER_EMAIL": "w63@example.invalid"})
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, env=env)


FOLDER = "experiments/2026-12-24/w63-best-of-n-verifier-mirage"


class TestCommitOrder(Scratch):
    """Negative controls for commit_order_check.py on throwaway git repositories."""

    def build(self, prereg_extra=(), results_edit=None, results_day=False, squash=False):
        repo = self.out("repo")
        exp = os.path.join(repo, FOLDER)
        os.makedirs(os.path.join(repo, "experiments", "2026-12-24"))
        day = os.path.join(repo, "experiments", "2026-12-24", "README.md")
        with open(day, "w") as fh:
            fh.write("# day\n")
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        os.makedirs(exp)
        for name in sorted(os.listdir(HERE)):
            src = os.path.join(HERE, name)
            if os.path.isfile(src) and name not in ("results.json", "SHA256SUMS", "RESULTS.md", "README.md"):
                cpmod.copy2(src, os.path.join(exp, name))
        for sub in ("fixtures", "pinned"):
            cpmod.copytree(os.path.join(HERE, sub), os.path.join(exp, sub))
        for name in prereg_extra:
            with open(os.path.join(exp, name), "w") as fh:
                fh.write("early\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "prereg: test")
        if squash:
            for name in ("results.json", "SHA256SUMS", "RESULTS.md", "README.md"):
                with open(os.path.join(exp, name), "w") as fh:
                    fh.write("r\n")
            git(repo, "reset", "-q", "--soft", "HEAD~1")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "prereg and results together")
            return repo, exp
        return repo, exp, day

    def add_results(self, repo, exp, day, edit=None, day_change=False):
        for name in ("results.json", "SHA256SUMS", "RESULTS.md", "README.md"):
            with open(os.path.join(exp, name), "w") as fh:
                fh.write("r\n")
        if edit:
            with open(os.path.join(exp, edit), "a") as fh:
                fh.write("# edited\n")
        if day_change:
            with open(day, "a") as fh:
                fh.write("row\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "results: test")

    def check(self, repo):
        return subprocess.run([PY, "-I", "-B", os.path.join(repo, FOLDER, "commit_order_check.py"), repo],
                              capture_output=True)

    def test_good_two_commits_exit_0(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day, day_change=True)
        r = self.check(repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_prereg_only_exit_3(self):
        repo, exp, day = self.build()
        r = self.check(repo)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)

    def test_results_in_prereg_commit_exit_1(self):
        repo, exp, day = self.build(prereg_extra=("results.json",))
        self.add_results(repo, exp, day)
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_results_md_in_prereg_commit_exit_1(self):
        repo, exp, day = self.build(prereg_extra=("RESULTS.md",))
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_results_commit_edits_code_exit_1(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day, edit="best_of_n.py")
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_results_commit_edits_prereg_exit_1(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day, edit="PREREG.md")
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_results_commit_edits_fixture_exit_1(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day, edit=os.path.join("fixtures", "v01_run_seed.args"))
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_edit_then_revert_exit_1(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day, edit="audit.py")
        git(repo, "checkout", "-q", "HEAD~1", "--", FOLDER + "/audit.py")
        git(repo, "commit", "-q", "-m", "revert audit")
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_same_commit_exit_1(self):
        repo, exp = self.build(squash=True)
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_uncommitted_edit_exit_1(self):
        repo, exp, day = self.build()
        self.add_results(repo, exp, day)
        with open(os.path.join(exp, "mutants.py"), "a") as fh:
            fh.write("# edited\n")
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_pin_mismatch_exit_1(self):
        repo, exp, day = self.build()
        with open(os.path.join(exp, "PREREG.md"), "a") as fh:
            fh.write("\n")
        # change a pin line instead: rewrite one pin digit
        with open(os.path.join(exp, "PREREG.md"), encoding="utf-8") as fh:
            t = fh.read()
        import re
        m = re.search(r"sha256 `([0-9a-f])", t)
        self.assertIsNotNone(m)
        i = m.start(1)
        t = t[:i] + ("0" if t[i] != "0" else "1") + t[i + 1:]
        with open(os.path.join(exp, "PREREG.md"), "w", encoding="utf-8") as fh:
            fh.write(t)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--amend", "-m", "prereg: bad pin")
        r = self.check(repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
