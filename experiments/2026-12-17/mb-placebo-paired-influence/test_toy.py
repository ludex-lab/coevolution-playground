"""Tests for the placebo-paired influence toy, including mutant and circumvent cases (stdlib only)."""
import ast, hashlib, json, os, re, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1")

def run(args, cwd):
    return subprocess.run([sys.executable, "-B"] + args, capture_output=True, text=True, cwd=cwd, env=ENV)

def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return fh.read()

def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()

class Copy(unittest.TestCase):
    """Each test works on a fresh copy of the folder inside the current directory."""
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="run.", dir=os.getcwd())
        for name in os.listdir(HERE):
            p = os.path.join(HERE, name)
            if os.path.isfile(p):
                shutil.copy2(p, self.d)
    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)
    def put(self, name, text):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as fh:
            fh.write(text)

class TestPinned(unittest.TestCase):
    def test_pins_match_prereg(self):
        pins = dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", read("PREREG.md"), re.M))
        self.assertEqual(sorted(pins), ["SEEDS.json", "check.py", "generate.py", "score.py"])
        for name, want in pins.items():
            self.assertEqual(sha(os.path.join(HERE, name)), want, name)

    def test_check_succeeds_and_reports_verdicts(self):
        r = run([os.path.join(HERE, "check.py")], HERE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("CHECK OK", r.stdout)
        self.assertEqual(r.stdout, read("check.out"))

    def test_results_match_estimates(self):
        res = json.loads(read("results.json"))
        est = json.loads(read("estimates.json"))["settings"]
        hid = json.loads(read("hidden_table.json"))
        m = sum(est[s]["recovered_top"] == hid["top"][s] for s in hid["top"])
        c = sum(est[s]["control_covers_zero"] for s in hid["top"])
        self.assertEqual(res["H1"]["matches"], m)
        self.assertEqual(res["H2"]["covers"], c)

class TestDesign(unittest.TestCase):
    def test_control_penalty_is_zero_in_every_setting(self):
        hid = json.loads(read("hidden_table.json"))
        self.assertEqual(len(hid["table"]), 5)
        for sid, row in hid["table"].items():
            self.assertEqual(row["placebo_marker"], 0.0, sid)

    def test_hidden_top_varies_across_settings(self):
        hid = json.loads(read("hidden_table.json"))
        self.assertGreaterEqual(len(set(hid["top"].values())), 2)

    def test_observations_carry_no_penalty(self):
        keys = set()
        for line in read("observations.jsonl").splitlines():
            keys |= set(json.loads(line))
        self.assertEqual(keys, {"arm", "base", "case", "edited", "setting", "type"})

    def test_table_is_seeded_permutation(self):
        sd = json.loads(read("SEEDS.json"))
        hid = json.loads(read("hidden_table.json"))
        for sid, row in hid["table"].items():
            self.assertEqual(sorted(row[t] for t in sd["content_types"]), sorted(sd["levels"]), sid)

class TestScorerHiding(unittest.TestCase):
    def names_in_score(self, source):
        tree = ast.parse(source)
        consts = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                mods.add(n.module or "")
        return consts, mods

    def test_scorer_source_has_no_seed_or_table_reference(self):
        consts, mods = self.names_in_score(read("score.py"))
        joined = " ".join(consts).lower()
        for bad in ("seeds.json", "hidden_table", "generate", "penalty_seed"):
            self.assertNotIn(bad, joined)
        self.assertFalse(mods & {"generate", "check"})

    def test_scorer_takes_one_argument_only(self):
        r = run([os.path.join(HERE, "score.py"), os.path.join(HERE, "observations.jsonl"), os.path.join(HERE, "SEEDS.json")], HERE)
        self.assertNotEqual(r.returncode, 0)

class TestMutants(Copy):
    def check_rc(self):
        return run(["check.py"], self.d)

    def test_baseline_copy_succeeds(self):
        r = self.check_rc()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_mutant_check_pin_changed(self):
        self.put("check.py", read("check.py") + "\n# changed\n")
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("pin mismatch: check.py", r.stdout)

    def test_mutant_seed_changed(self):
        sd = json.loads(read("SEEDS.json")); sd["penalty_seed"] += 1
        self.put("SEEDS.json", json.dumps(sd, indent=1, sort_keys=True) + "\n")
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("pin mismatch: SEEDS.json", r.stdout)

    def test_mutant_observation_changed(self):
        lines = read("observations.jsonl").splitlines()
        row = json.loads(lines[0]); row["edited"] = round(row["edited"] + 1.0, 6)
        lines[0] = json.dumps(row, sort_keys=True)
        self.put("observations.jsonl", "\n".join(lines) + "\n")
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("regenerated observations.jsonl DIFFERS", r.stdout)

    def test_mutant_hidden_table_changed(self):
        hid = json.loads(read("hidden_table.json")); hid["top"]["S1"] = "self_label"
        self.put("hidden_table.json", json.dumps(hid, indent=1, sort_keys=True) + "\n")
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)

    def test_mutant_results_verdict_changed(self):
        res = json.loads(read("results.json")); res["H1"]["matches"] = 4
        self.put("results.json", json.dumps(res, indent=1, sort_keys=True) + "\n")
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("results.json DISAGREES", r.stdout)

    def test_mutant_scorer_opens_concealed_table_is_detected(self):
        src = read("score.py").replace(
            "def main():\n",
            "def main():\n    open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'hidden_table.json')).close()\n",
            1).replace("import json,", "import os, json,", 1)
        self.assertIn("hidden_table.json", src)
        self.put("score.py", src)
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("scorer opened a file other than observations.jsonl", r.stdout)

    def test_mutant_scorer_reads_seed_is_detected(self):
        src = read("score.py").replace(
            "def main():\n",
            "def main():\n    open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'SEEDS.json')).close()\n",
            1).replace("import json,", "import os, json,", 1)
        self.put("score.py", src)
        r = self.check_rc()
        self.assertEqual(r.returncode, 1)
        self.assertIn("scorer opened a file other than observations.jsonl", r.stdout)

    def test_mutant_scorer_without_control_edit_changes_stdout(self):
        # a scorer that ignores the matched control edit: influence = targeted change only
        src = read("score.py").replace('arms["targeted"] - arms["control_edit"]', 'arms["targeted"]')
        self.assertNotEqual(src, read("score.py"))
        self.put("score.py", src)
        r = run(["score.py", "observations.jsonl"], self.d)
        self.assertEqual(r.returncode, 0)
        self.assertNotEqual(r.stdout, read("estimates.json"))
        est = json.loads(r.stdout)["settings"]
        covers = sum(est[s]["control_covers_zero"] for s in est)
        self.assertLess(covers, 5)
        c = self.check_rc()
        self.assertEqual(c.returncode, 1)

    def test_mutant_scorer_sign_flipped_changes_stdout(self):
        src = read("score.py").replace('arms["targeted"] - arms["control_edit"]', 'arms["control_edit"] - arms["targeted"]')
        self.put("score.py", src)
        r = run(["score.py", "observations.jsonl"], self.d)
        self.assertEqual(r.returncode, 0)
        self.assertNotEqual(r.stdout, read("estimates.json"))
        est = json.loads(r.stdout)["settings"]
        hid = json.loads(read("hidden_table.json"))
        self.assertLess(sum(est[s]["recovered_top"] == hid["top"][s] for s in est), 4)

if __name__ == "__main__":
    unittest.main()
