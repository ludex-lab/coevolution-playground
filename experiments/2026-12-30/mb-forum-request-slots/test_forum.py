import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sim  # noqa: E402
import run  # noqa: E402

SEEDS = sim.locked_seeds()[:12]


def traced(seed, arm):
    return sim.run_arm(seed, arm, sim.make_world(seed), trace=True)


class TraceChecks(unittest.TestCase):
    def test_deterministic_replay_traces(self):
        for seed in SEEDS:
            for arm in sim.ARMS:
                a = traced(seed, arm)
                b = traced(seed, arm)
                self.assertEqual(a["rounds"], b["rounds"])
                self.assertEqual(a["final"], b["final"])
                self.assertEqual(len(a["rounds"]), sim.N_ROUNDS)

    def test_random_copy_matches_random_trace(self):
        total_a = 0
        total_b = 0
        for seed in sim.locked_seeds():
            a = traced(seed, "random")
            b = traced(seed, "random-copy")
            self.assertEqual(a["rounds"], b["rounds"])
            total_a += a["complete"]
            total_b += b["complete"]
        self.assertEqual(total_a - total_b, 0)

    def test_slot_capacity_from_traces(self):
        seen_request_posts = 0
        for seed in SEEDS:
            for arm in sim.ARMS:
                tr = traced(seed, arm)
                for rd in tr["rounds"]:
                    self.assertLessEqual(len(rd["slots"]), 3)
                    posts = [s for s in rd["slots"] if s["kind"] == "post" and s["fact"] is not None]
                    if arm == "request":
                        self.assertEqual(rd["slots"][0]["kind"], "request")
                        self.assertLessEqual(len(posts), 2)
                        seen_request_posts += len(posts)
                    if arm == "random-2":
                        self.assertLessEqual(len([s for s in rd["slots"] if s["kind"] == "post"]), 2)
        self.assertGreater(seen_request_posts, 0)

    def test_rotation_matches_rule_in_traces(self):
        for seed in SEEDS[:4]:
            for arm in sim.ARMS:
                tr = traced(seed, arm)
                for rd in tr["rounds"]:
                    agents = tuple(s["agent"] for s in rd["slots"])
                    rot = sim.rotation(rd["round"])
                    if arm == "random-2":
                        self.assertEqual(agents, rot[1:])
                    else:
                        self.assertEqual(agents, rot)

    def test_no_agent_loses_a_fact(self):
        for seed in SEEDS:
            for arm in sim.ARMS:
                tr = traced(seed, arm)
                prev = tr["start"]["known"]
                for rd in tr["rounds"]:
                    self.assertEqual(rd["before"], prev)
                    for ag in range(sim.N_AGENTS):
                        self.assertTrue(set(rd["before"][ag]) <= set(rd["after"][ag]))
                    prev = rd["after"]
                self.assertEqual(prev, tr["final"])

    def test_speakers_use_start_of_round_knowledge(self):
        for seed in SEEDS:
            for arm in sim.ARMS:
                tr = traced(seed, arm)
                for rd in tr["rounds"]:
                    for s in rd["slots"]:
                        if s["kind"] == "post" and s["fact"] is not None:
                            self.assertIn(s["fact"], rd["before"][s["agent"]])

    def test_arms_start_identical(self):
        for seed in SEEDS:
            starts = [traced(seed, arm)["start"] for arm in list(sim.ARMS) + ["random-copy"]]
            for st in starts[1:]:
                self.assertEqual(st, starts[0])
            w = sim.make_world(seed)
            self.assertEqual(starts[0]["known"], sim.snapshot(w["known"]))
            self.assertEqual(starts[0]["needs"], tuple(tuple(n) for n in w["needs"]))
            self.assertEqual(starts[0]["listening"], tuple(tuple(x) for x in w["listening"]))
            for n in w["needs"]:
                self.assertEqual(len(set(n)), 4)

    def test_request_answers_follow_window(self):
        answered = 0
        for seed in SEEDS:
            tr = traced(seed, "request")
            for rd in tr["rounds"]:
                posted = []
                for s in rd["slots"][1:]:
                    if s["fact"] is None:
                        continue
                    window = rd["requests_seen"][-sim.WINDOW:]
                    eligible = [f for f in window if f in rd["before"][s["agent"]] and f not in posted]
                    if s["mode"] == "answer":
                        answered += 1
                        self.assertIn(s["fact"], eligible)
                        newest = None
                        for f in reversed(window):
                            if f in rd["before"][s["agent"]] and f not in posted:
                                newest = f
                                break
                        self.assertEqual(s["fact"], newest)
                    else:
                        self.assertEqual(eligible, [])
                    posted.append(s["fact"])
        self.assertGreater(answered, 0)

    def test_requests_name_missing_needs(self):
        count = 0
        for seed in SEEDS:
            tr = traced(seed, "request")
            needs = tr["start"]["needs"]
            for rd in tr["rounds"]:
                s = rd["slots"][0]
                if s["fact"] is not None:
                    count += 1
                    self.assertIn(s["fact"], needs[s["agent"]])
                    self.assertNotIn(s["fact"], rd["before"][s["agent"]])
        self.assertGreater(count, 0)

    def test_no_repeat_prefers_unposted(self):
        fresh_seen = 0
        for seed in SEEDS:
            tr = traced(seed, "no-repeat")
            ever = set()
            for rd in tr["rounds"]:
                for s in rd["slots"]:
                    if s["fact"] is None:
                        self.assertEqual(rd["before"][s["agent"]], ())
                        continue
                    unposted = [f for f in rd["before"][s["agent"]] if f not in ever]
                    if s["mode"] == "fresh":
                        fresh_seen += 1
                        self.assertIn(s["fact"], unposted)
                    else:
                        self.assertEqual(unposted, [])
                    ever.add(s["fact"])
        self.assertGreater(fresh_seen, 0)

    def test_seed_sets_disjoint(self):
        locked = set(sim.locked_seeds())
        cal = set()
        aud = set()
        for b in range(sim.N_BATCHES):
            cal.update(sim.batch_seeds(sim.CALIBRATION_LABEL, b))
            aud.update(sim.batch_seeds(sim.AUDIT_LABEL, b))
        self.assertEqual(len(locked), 100)
        self.assertEqual(len(cal), 4000)
        self.assertEqual(len(aud), 4000)
        self.assertFalse(locked & cal)
        self.assertFalse(locked & aud)
        self.assertFalse(cal & aud)


class OutFolderChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, *args):
        proc = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(HERE, "run.py")] + list(args),
            capture_output=True, cwd=self.tmp,
        )
        return proc.returncode, proc.stderr.decode()

    def test_missing_out(self):
        code, err = self.call()
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)

    def test_tool_folder(self):
        code, err = self.call("--out", os.path.realpath(HERE))
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)

    def test_inside_tool_folder(self):
        code, err = self.call("--out", os.path.join(os.path.realpath(HERE), "sub-out"))
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)
        self.assertFalse(os.path.exists(os.path.join(HERE, "sub-out")))

    def test_above_tool_folder(self):
        code, err = self.call("--out", os.path.dirname(os.path.realpath(HERE)))
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)

    def test_non_empty_dir(self):
        d = os.path.join(self.tmp, "full")
        os.mkdir(d)
        with open(os.path.join(d, "x.txt"), "w") as fh:
            fh.write("x")
        code, err = self.call("--out", d)
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)

    def test_existing_file(self):
        f = os.path.join(self.tmp, "file")
        with open(f, "w") as fh:
            fh.write("x")
        code, err = self.call("--out", f)
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)

    def test_symlink_in_path(self):
        real = os.path.join(self.tmp, "real")
        os.mkdir(real)
        link = os.path.join(self.tmp, "link")
        os.symlink(real, link)
        code, err = self.call("--out", os.path.join(link, "out"))
        self.assertEqual(code, 2)
        self.assertIn("DENY", err)
        code, err = self.call("--out", link)
        self.assertEqual(code, 2)

    def test_new_folder_runs(self):
        d = os.path.join(self.tmp, "new")
        code, err = self.call("--out", d)
        self.assertEqual(code, 0, err)
        for name in ("results.json", "RESULTS.md", "calibration.json", "audit.json", "README.md"):
            self.assertTrue(os.path.isfile(os.path.join(d, name)), name)
        code, err = self.call("--out", d)
        self.assertEqual(code, 2)


class GeneratedOutputChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.realpath(tempfile.mkdtemp())
        cls.out = os.path.join(cls.tmp, "gen")
        proc = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(HERE, "run.py"), "--out", cls.out],
            capture_output=True,
        )
        cls.code = proc.returncode

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def load(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as fh:
            return fh.read()

    def test_generated(self):
        self.assertEqual(self.code, 0)

    def test_h1_beside_no_repeat_in_json(self):
        data = json.loads(self.load("results.json"))
        h1 = data["h1"]
        self.assertIn(h1["outcome"], ("HELD", "FAILED"))
        self.assertEqual(h1["request_minus_no_repeat"], data["differences"]["request_minus_no_repeat"])
        self.assertEqual(h1["caveat"], sim.CAVEAT)
        for key in ("calibration", "audit"):
            s = data["prior"][key]
            self.assertIn("mean_request_minus_no_repeat", s)
            self.assertEqual(s["caveat"], sim.CAVEAT)
        for name in ("calibration.json", "audit.json"):
            prior = json.loads(self.load(name))
            self.assertIn("mean_request_minus_no_repeat", prior["summary"])
            self.assertEqual(prior["summary"]["caveat"], sim.CAVEAT)
            for b in prior["batches"]:
                self.assertIn("request_minus_no_repeat", b["h1"])
                self.assertEqual(b["h1"]["caveat"], sim.CAVEAT)

    def test_h1_beside_no_repeat_in_text(self):
        data = json.loads(self.load("results.json"))
        h1 = data["h1"]
        diff = h1["request_minus_no_repeat"]
        for name in ("RESULTS.md", "README.md"):
            text = self.load(name)
            lines = [ln for ln in text.splitlines() if "H1" in ln and h1["outcome"] in ln]
            self.assertTrue(lines, name)
            for ln in lines:
                self.assertIn("request - no-repeat = " + diff, ln, name)
                self.assertIn(sim.CAVEAT, ln, name)
            for ln in text.splitlines():
                if "prior HELD rate" in ln:
                    self.assertIn("mean request - no-repeat = ", ln, name)
                    self.assertIn(sim.CAVEAT, ln, name)
        row = run.day_row(h1)
        self.assertIn("H1 " + h1["outcome"], row)
        self.assertIn("request - no-repeat = " + diff, row)
        self.assertIn(sim.CAVEAT, row)

    def test_exact_fractions(self):
        data = json.loads(self.load("results.json"))
        from fractions import Fraction
        vals = {}
        for arm, a in data["arms"].items():
            f = Fraction(a["complete_agents"], a["total_agents"])
            self.assertEqual(sim.frac_text(f), a["fraction"])
            vals[arm] = f
        self.assertEqual(sim.frac_text(vals["request"] - vals["random"]), data["h1"]["request_minus_random"])
        self.assertEqual(vals["random-copy"], vals["random"])
        diff = vals["request"] - vals["random"]
        self.assertEqual(data["h1"]["outcome"], "HELD" if diff >= Fraction(1, 5) else "FAILED")

    def test_sanity_recorded(self):
        data = json.loads(self.load("results.json"))
        s = data["sanity"]
        for key in ("deterministic_replay", "slot_capacity", "no_fact_lost", "identical_start", "random_copy_difference"):
            self.assertTrue(s[key]["ok"], key)
        text = self.load("RESULTS.md")
        for label in ("Deterministic replay", "Second copy of random", "Slot capacity", "No agent loses a fact", "identical facts, needs and listening"):
            self.assertIn(label, text)

    def test_committed_results_match_if_present(self):
        path = os.path.join(HERE, "results.json")
        if not os.path.exists(path):
            self.assertFalse(os.path.exists(os.path.join(HERE, "SHA256SUMS")))
            return
        for name in ("results.json", "RESULTS.md", "calibration.json", "audit.json", "README.md"):
            with open(os.path.join(HERE, name), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), self.load(name), name)


class CommitOrderChecks(unittest.TestCase):
    def test_prereg_digest_pinned(self):
        with open(os.path.join(HERE, "PREREG.md"), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        import commit_order_check
        self.assertEqual(digest, commit_order_check.PREREG_DIGEST)

    def test_commit_state_exit(self):
        proc = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(HERE, "commit_order_check.py")],
            capture_output=True,
        )
        if os.path.exists(os.path.join(HERE, "results.json")):
            self.assertEqual(proc.returncode, 0, proc.stdout.decode() + proc.stderr.decode())
        else:
            self.assertEqual(proc.returncode, 3, proc.stdout.decode() + proc.stderr.decode())


if __name__ == "__main__":
    unittest.main()
