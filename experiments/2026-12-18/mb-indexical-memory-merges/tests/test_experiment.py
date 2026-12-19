"""Tests for the indexical memory-merge toy (stdlib unittest only)."""
import hashlib, json, os, subprocess, sys, unittest
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import generate  # noqa: E402
import score  # noqa: E402
import stores  # noqa: E402

PY = [sys.executable, "-B"]
ENV = dict(os.environ, PYTHONSAFEPATH="1", PYTHONDONTWRITEBYTECODE="1")


def run(args, cwd=HERE):
    return subprocess.run(PY + args, cwd=cwd, capture_output=True, text=True, env=ENV)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def cfg():
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        return json.load(fh)


_COUNTER = [0]


class WorkDir:
    """Scratch directory ./run.<n> inside the experiment folder, removed on exit."""
    def __enter__(self):
        while True:
            _COUNTER[0] += 1
            path = os.path.join(HERE, f"run.{os.getpid()}.{_COUNTER[0]}")
            try:
                os.mkdir(path)
                break
            except FileExistsError:
                continue
        self.name = path
        return path

    def __exit__(self, *exc):
        remove_tree(self.name)
        return False


def remove_tree(path):
    for root, dirs, files in os.walk(path, topdown=False):
        for f in files:
            os.remove(os.path.join(root, f))
        for d in dirs:
            os.rmdir(os.path.join(root, d))
    os.rmdir(path)


def copy_file(src, dst):
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        fo.write(fi.read())


def workdir():
    return WorkDir()


def copy_experiment(dst):
    for name in ["PREREG.md", "SEEDS.json", "generate.py", "stores.py", "score.py", "check.py",
                 "histories.jsonl", "metrics.json", "check.out"]:
        copy_file(os.path.join(HERE, name), os.path.join(dst, name))


class TempCase(unittest.TestCase):
    def setUp(self):
        self._work = workdir()
        self.d = self._work.__enter__()
        copy_experiment(self.d)

    def tearDown(self):
        remove_tree(self.d)


class TestGenerator(unittest.TestCase):
    def test_deterministic(self):
        a = generate.generate(cfg())
        b = generate.generate(cfg())
        self.assertEqual(a, b)

    def test_committed_histories_match_generator(self):
        fresh = "".join(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n" for r in generate.generate(cfg()))
        with open(os.path.join(HERE, "histories.jsonl"), encoding="utf-8") as fh:
            self.assertEqual(fresh, fh.read())

    def test_pair_symmetry(self):
        rows = generate.generate(cfg())
        self.assertEqual(len(rows), 120)
        for p in rows:
            self.assertEqual(len(p["facts"]), 4)
            self.assertEqual(len(p["relative"]), 4)
            self.assertEqual(len(p["explicit"]), 4)
            self.assertEqual(p["probes"], [{"owner": f["owner"], "relation": f["relation"]} for f in p["facts"]])
            values = [f["value"] for f in p["facts"]]
            self.assertEqual(len(set(values)), 4)
            for v_rel, v_exp, f in zip(p["relative"], p["explicit"], p["facts"]):
                self.assertIn(f["value"], v_rel)
                self.assertIn(f["value"], v_exp)
            for line in p["explicit"]:
                self.assertNotRegex(line.split(": ", 1)[1], r"\b(my|your|our)\b")

    def test_stratum_counts(self):
        rows = generate.generate(cfg())
        for s in cfg()["strata"]:
            self.assertEqual(sum(1 for p in rows if p["stratum"] == s), 30)


class TestStores(unittest.TestCase):
    def test_stores_ignore_ground_truth(self):
        p = generate.generate(cfg())[0]
        q = json.loads(json.dumps(p))
        q["facts"] = []
        q["probes"] = []
        for cls in stores.STORES:
            a = cls(p["speakers"]); a.ingest(p["relative"])
            b = cls(q["speakers"]); b.ingest(q["relative"])
            self.assertEqual(a.slots, b.slots)

    def test_context_scoped_quote_attribution(self):
        st = stores.ContextScoped(["Ada", "Ben"])
        st.ingest(['Ben: Ada told me, "my mom\'s favorite thing is a teal kite."'])
        self.assertEqual(st.retrieve("Ada", "mom"), "a teal kite")
        self.assertIsNone(st.retrieve("Ben", "mom"))

    def test_speaker_only_quote_misattribution(self):
        st = stores.SpeakerOnly(["Ada", "Ben"])
        st.ingest(['Ben: Ada told me, "my mom\'s favorite thing is a teal kite."'])
        self.assertEqual(st.retrieve("Ben", "mom"), "a teal kite")

    def test_context_scoped_abstains_on_unaddressed_three_speaker_your(self):
        st = stores.ContextScoped(["Ada", "Ben", "Cy"])
        st.ingest(["Cy: your dad's favorite thing is a jade drum."])
        self.assertEqual(st.retrieve("Ada", "dad"), stores.ABSTAIN)

    def test_context_scoped_uses_addressee_tag(self):
        st = stores.ContextScoped(["Ada", "Ben", "Cy"])
        st.ingest(["Cy: @Ben your dad's favorite thing is a jade drum."])
        self.assertEqual(st.retrieve("Ben", "dad"), "a jade drum")
        self.assertIsNone(st.retrieve("Ada", "dad"))

    def test_phrase_keyed_merges_relative_but_not_explicit(self):
        rel = stores.PhraseKeyed(["Ada", "Ben"])
        rel.ingest(["Ada: my mom's favorite thing is a teal kite.", "Ben: my mom's favorite thing is a jade drum."])
        self.assertEqual(rel.retrieve("Ada", "mom"), "a jade drum")
        exp = stores.PhraseKeyed(["Ada", "Ben"])
        exp.ingest(["Ada: Ada's mom's favorite thing is a teal kite.", "Ben: Ben's mom's favorite thing is a jade drum."])
        self.assertEqual(exp.retrieve("Ada", "mom"), "a teal kite")


class TestChecks(TempCase):
    def test_check_output_matches_committed(self):
        r = run(["check.py"], cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(HERE, "check.out"), encoding="utf-8") as fh:
            self.assertEqual(r.stdout, fh.read())

    def test_score_reproduces_metrics(self):
        before = sha(os.path.join(HERE, "metrics.json"))
        r = run(["score.py"], cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sha(os.path.join(self.d, "metrics.json")), before)

    def test_criteria_reported_truthfully(self):
        with open(os.path.join(HERE, "metrics.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        with open(os.path.join(HERE, "check.out"), encoding="utf-8") as fh:
            out = fh.read()
        for k in ("M1", "H1", "H2"):
            self.assertIn(m["criteria"][k]["status"], ("HELD", "FAILED"))
        self.assertIn("H2 (3-speaker group chat ceiling, stratum 4, 30 pairs): " + m["criteria"]["H2"]["status"], out)

    def test_mutant_histories_change_exit_code(self):
        hp = os.path.join(self.d, "histories.jsonl")
        with open(hp, encoding="utf-8") as fh:
            lines = fh.readlines()
        row = json.loads(lines[0])
        row["relative"][0] = row["relative"][0].replace("favorite", "favourite")
        lines[0] = json.dumps(row, sort_keys=True) + "\n"
        with open(hp, "w", encoding="utf-8") as fh:
            fh.writelines(lines)
        r = run(["check.py"], cwd=self.d)
        self.assertNotEqual(r.returncode, 0)

    def test_mutant_metrics_change_exit_code(self):
        mp = os.path.join(self.d, "metrics.json")
        with open(mp, encoding="utf-8") as fh:
            m = json.load(fh)
        m["criteria"]["H2"]["status"] = "HELD" if m["criteria"]["H2"]["status"] == "FAILED" else "FAILED"
        with open(mp, "w", encoding="utf-8") as fh:
            json.dump(m, fh, indent=2, sort_keys=True)
        r = run(["check.py"], cwd=self.d)
        self.assertNotEqual(r.returncode, 0)

    def test_mutant_store_changes_stdout(self):
        sp = os.path.join(self.d, "stores.py")
        with open(sp, encoding="utf-8") as fh:
            s = fh.read()
        s2 = s.replace('owner = p["quoted"] if p["quoted"] is not None else speaker', "owner = speaker")
        self.assertNotEqual(s, s2)
        with open(sp, "w", encoding="utf-8") as fh:
            fh.write(s2)
        run(["score.py"], cwd=self.d)
        r = run(["check.py"], cwd=self.d)
        with open(os.path.join(HERE, "check.out"), encoding="utf-8") as fh:
            base = fh.read()
        self.assertTrue(r.returncode != 0 or r.stdout != base)


def git(cwd, *a):
    return subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True,
                          env=dict(ENV, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid"))


class TestCommitOrder(unittest.TestCase):
    EXP = os.path.join("experiments", "2026-12-18", "mb-indexical-memory-merges")

    def build(self, d, mutate_after=False, same_commit=False):
        repo = os.path.join(d, "repo")
        exp = os.path.join(repo, self.EXP)
        os.makedirs(exp)
        git(repo, "init", "-q")
        with open(os.path.join(repo, "base.txt"), "w") as fh:
            fh.write("base\n")
        git(repo, "add", "base.txt")
        git(repo, "commit", "-q", "-m", "base")
        for n in ["PREREG.md", "SEEDS.json", "generate.py", "stores.py", "score.py", "check.py"]:
            copy_file(os.path.join(HERE, n), os.path.join(exp, n))
        if same_commit:
            for n in ["histories.jsonl", "metrics.json", "check.out", "README.md"]:
                copy_file(os.path.join(HERE, n), os.path.join(exp, n))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "prereg")
        if not same_commit:
            for n in ["histories.jsonl", "metrics.json", "check.out", "README.md", "commit_order_check.py", "SHA256SUMS"]:
                copy_file(os.path.join(HERE, n), os.path.join(exp, n))
            os.makedirs(os.path.join(exp, "tests"))
            copy_file(os.path.join(HERE, "tests", "test_experiment.py"), os.path.join(exp, "tests", "test_experiment.py"))
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "results")
        if mutate_after:
            with open(os.path.join(exp, "stores.py"), "a") as fh:
                fh.write("\n# changed later\n")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "later change")
        return exp

    def test_order_ok(self):
        with workdir() as d:
            exp = self.build(d)
            r = run(["commit_order_check.py"], cwd=exp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("commit-order OK", r.stdout)

    def test_changed_prereg_file_detected(self):
        with workdir() as d:
            exp = self.build(d, mutate_after=True)
            r = run(["commit_order_check.py"], cwd=exp)
            self.assertNotEqual(r.returncode, 0)

    def test_same_commit_detected(self):
        with workdir() as d:
            exp = self.build(d, same_commit=True)
            r = run(["commit_order_check.py"], cwd=exp)
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
