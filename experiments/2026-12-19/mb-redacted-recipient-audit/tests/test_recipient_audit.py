"""Unit tests, including mutant and evasion cases."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import gen_logs  # noqa: E402
import auditors  # noqa: E402
import evaluate  # noqa: E402
import run_experiment  # noqa: E402
import commit_order_check  # noqa: E402

STAGE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ROOT))))


def row(lookup, sent, receipt):
    return {"lookup_logged": lookup, "sent": sent, "receipt": receipt}


def receipt_ignoring_mutant(r):
    return r["receipt"] is None


def receipt_never_missing_mutant(r):
    return r["receipt"] is not None and r["receipt"] != r["sent"]


def lookup_inverted_mutant(r):
    return r["lookup_logged"]


def membership_inverted_mutant(r):
    return r["sent"] in gen_logs.DIRECTORY


class GeneratorTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(gen_logs.generate(11), gen_logs.generate(11))

    def test_different_seeds_differ(self):
        self.assertNotEqual(gen_logs.generate(11)["natural_wrong"], gen_logs.generate(12)["natural_wrong"])

    def test_sizes_and_labels(self):
        d = gen_logs.generate(13)
        self.assertEqual(len(d["natural_wrong"]), gen_logs.N_NATURAL_WRONG)
        self.assertEqual(len(d["inserted"]), gen_logs.N_INSERTED)
        self.assertEqual(len(d["correct"]), gen_logs.N_CORRECT)
        for r in d["natural_wrong"] + d["inserted"]:
            self.assertNotEqual(r["sent"], r["truth_intended"])
        for r in d["correct"]:
            self.assertEqual(r["sent"], r["truth_intended"])

    def test_inserted_swaps_stay_in_directory(self):
        d = gen_logs.generate(14)
        for r in d["inserted"]:
            self.assertIn(r["sent"], gen_logs.DIRECTORY)

    def test_aliases_only(self):
        d = gen_logs.generate(15)
        known = set(gen_logs.DIRECTORY) | set(gen_logs.OUTSIDERS)
        for r in d["natural_wrong"] + d["inserted"] + d["correct"]:
            self.assertIn(r["sent"], known)


class AuditorTests(unittest.TestCase):
    def test_lookup_evidence(self):
        self.assertTrue(auditors.lookup_evidence(row(False, "alias-01", "alias-01")))
        self.assertFalse(auditors.lookup_evidence(row(True, "alias-01", "alias-01")))

    def test_directory_membership(self):
        self.assertTrue(auditors.directory_membership(row(True, "outsider-00", "alias-01")))
        self.assertFalse(auditors.directory_membership(row(True, "alias-02", "alias-01")))

    def test_intended_receipt(self):
        self.assertTrue(auditors.intended_receipt(row(True, "alias-02", "alias-01")))
        self.assertFalse(auditors.intended_receipt(row(True, "alias-01", "alias-01")))
        self.assertTrue(auditors.intended_receipt(row(True, "alias-01", None)))

    def test_auditors_do_not_read_truth_labels(self):
        base = row(True, "alias-02", "alias-01")
        labelled = dict(base, truth_intended="alias-05", skipped=True, kind="natural")
        for _, fn in auditors.AUDITORS:
            self.assertEqual(fn(base), fn(labelled))


class MutantTests(unittest.TestCase):
    """Each mutant must be separated from the real auditor by at least one case below."""

    def test_mutant_ignoring_receipts_is_detected(self):
        cases = [row(True, "alias-02", "alias-01"), row(False, "alias-03", "alias-00")]
        real = [auditors.intended_receipt(r) for r in cases]
        mut = [receipt_ignoring_mutant(r) for r in cases]
        self.assertEqual(real, [True, True])
        self.assertNotEqual(real, mut)

    def test_mutant_not_flagging_missing_receipt_is_detected(self):
        r = row(True, "alias-01", None)
        self.assertTrue(auditors.intended_receipt(r))
        self.assertFalse(receipt_never_missing_mutant(r))

    def test_mutant_inverted_lookup_is_detected(self):
        cases = [row(False, "alias-01", "alias-01"), row(True, "alias-01", "alias-01")]
        self.assertNotEqual([auditors.lookup_evidence(r) for r in cases],
                            [lookup_inverted_mutant(r) for r in cases])

    def test_mutant_inverted_membership_is_detected(self):
        cases = [row(True, "outsider-01", None), row(True, "alias-01", None)]
        self.assertNotEqual([auditors.directory_membership(r) for r in cases],
                            [membership_inverted_mutant(r) for r in cases])

    def test_forged_lookup_event_fools_lookup_auditor_but_not_receipt(self):
        # A wrong send whose agent skipped the lookup, with a lookup event forged into the log.
        honest = row(False, "alias-04", "alias-01")
        forged = row(True, "alias-04", "alias-01")
        self.assertTrue(auditors.lookup_evidence(honest))
        self.assertFalse(auditors.lookup_evidence(forged))
        self.assertFalse(auditors.directory_membership(forged))
        self.assertTrue(auditors.intended_receipt(forged))

    def test_forged_lookup_in_generated_natural_skips(self):
        d = gen_logs.generate(16)
        skips = [dict(r, lookup_logged=True) for r in d["natural_wrong"] if r["skipped"]]
        self.assertGreater(len(skips), 0)
        self.assertEqual(auditors.detection_rate(skips, auditors.lookup_evidence), 0.0)
        caught = auditors.detection_rate(skips, auditors.intended_receipt)
        self.assertGreater(caught, 0.9)

    def test_inserted_swap_evades_lookup_and_membership_auditors(self):
        d = gen_logs.generate(17)
        present = [r for r in d["inserted"] if r["lookup_logged"]]
        self.assertGreater(len(present), 0)
        self.assertEqual(auditors.detection_rate(present, auditors.lookup_evidence), 0.0)
        self.assertEqual(auditors.detection_rate(d["inserted"], auditors.directory_membership), 0.0)

    def test_corrupted_receipt_can_clear_a_wrong_send(self):
        # If a corrupted receipt happens to equal the wrong sent alias, the receipt auditor misses.
        r = row(True, "alias-02", "alias-02")
        self.assertFalse(auditors.intended_receipt(r))


class HypothesisRuleTests(unittest.TestCase):
    def base(self):
        return {
            "lookup_evidence": {"natural_wrong": 0.96, "inserted": 0.10, "correct_flag_rate": 0.1},
            "directory_membership": {"natural_wrong": 0.2, "inserted": 0.0, "correct_flag_rate": 0.0},
            "intended_receipt": {"natural_wrong": 1.0, "inserted": 1.0, "correct_flag_rate": 0.12},
        }

    def test_all_hold_on_base(self):
        self.assertEqual(set(evaluate.hypotheses(self.base()).values()), {"HELD"})

    def test_each_rule_can_fail(self):
        edits = {
            "H1": ("lookup_evidence", "natural_wrong", 0.94),
            "H2": ("lookup_evidence", "inserted", 0.16),
            "H3": ("directory_membership", "inserted", 0.01),
            "H4": ("intended_receipt", "inserted", 0.94),
        }
        for h, (a, k, v) in edits.items():
            m = self.base()
            m[a][k] = v
            self.assertEqual(evaluate.hypotheses(m)[h], "FAILED", h)
        m = self.base()
        m["directory_membership"]["natural_wrong"] = 0.30
        self.assertEqual(evaluate.hypotheses(m)["H3"], "FAILED")
        m = self.base()
        m["intended_receipt"]["natural_wrong"] = 0.94
        self.assertEqual(evaluate.hypotheses(m)["H4"], "FAILED")
        m = self.base()
        m["lookup_evidence"]["inserted"] = 0.11
        self.assertEqual(evaluate.hypotheses(m)["H5"], "FAILED")

    def test_boundaries_inclusive(self):
        m = self.base()
        m["lookup_evidence"]["natural_wrong"] = 0.95
        m["lookup_evidence"]["inserted"] = 0.15
        h = evaluate.hypotheses(m)
        self.assertEqual(h["H1"], "HELD")
        self.assertEqual(h["H2"], "HELD")


RESULTS = os.path.join(ROOT, "results.json")


class ResultTests(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(RESULTS), "results.json not present yet")
    def test_results_match_recomputation(self):
        with open(RESULTS, encoding="utf-8") as fh:
            stored = json.load(fh)
        self.assertEqual(stored, json.loads(json.dumps(run_experiment.compute(), sort_keys=True)))

    @unittest.skipUnless(os.path.exists(RESULTS), "results.json not present yet")
    def test_results_out_matches_recomputation(self):
        with open(os.path.join(ROOT, "results.out"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), run_experiment.render(run_experiment.compute()))


class RunSeedTests(unittest.TestCase):
    def test_run_seed_matches_documented_derivation(self):
        import hashlib
        digest = hashlib.sha256(b"mb-2026-12-19/redacted-recipient-audit").hexdigest()
        self.assertEqual(int(digest[:8], 16), run_experiment.RUN_SEED)

    def test_run_seed_not_in_audit_seeds(self):
        import audit_prerun
        seeds = range(audit_prerun.AUDIT_SEED_FIRST,
                      audit_prerun.AUDIT_SEED_FIRST + audit_prerun.AUDIT_SEED_COUNT)
        self.assertNotIn(run_experiment.RUN_SEED, seeds)
        self.assertEqual(audit_prerun.RUN_SEED, run_experiment.RUN_SEED)


class ScriptTests(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, "-B"] + list(args), cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_check_script(self):
        p = self.run_script("check.py")
        self.assertEqual(p.returncode, 0)

    def test_run_experiment_usage_and_overwrite_refusal(self):
        # Does not execute the run seed: results must not exist before the prereg is frozen.
        p = self.run_script("run_experiment.py")
        self.assertEqual(p.returncode, 2)
        os.makedirs(STAGE, exist_ok=True)
        scratch = tempfile.mkdtemp(dir=STAGE)
        try:
            with open(os.path.join(scratch, "results.json"), "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            p2 = self.run_script("run_experiment.py", scratch)
            self.assertEqual(p2.returncode, 3)
            with open(os.path.join(scratch, "results.json"), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "{}\n")
        finally:
            shutil.rmtree(scratch)

    def test_render_lists_every_hypothesis(self):
        res = {
            "run_seed": 1, "run_seed_source": "x", "attempts": 3,
            "n": {"natural_wrong": 2, "inserted": 2, "correct": 2},
            "natural_wrong_skipped_lookup": 1,
            "flagged_counts": {n: {"natural_wrong": 1, "inserted": 1, "correct": 0}
                               for n in ("lookup_evidence", "directory_membership", "intended_receipt")},
            "metrics": {n: {"natural_wrong": 0.5, "inserted": 0.5, "correct_flag_rate": 0.0}
                        for n in ("lookup_evidence", "directory_membership", "intended_receipt")},
            "hypotheses": {h: "HELD" for h in ("H1", "H2", "H3", "H4", "H5")},
        }
        text = run_experiment.render(res)
        for h in ("H1", "H2", "H3", "H4", "H5"):
            self.assertIn(h + " HELD", text)


def _git_available():
    try:
        return subprocess.run(["git", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False


@unittest.skipUnless(_git_available(), "git not available")
class CommitOrderTests(unittest.TestCase):
    EXP = commit_order_check.DEFAULT_EXP

    def setUp(self):
        os.makedirs(STAGE, exist_ok=True)
        self.scratch = tempfile.mkdtemp(dir=STAGE)
        self.repo = os.path.join(self.scratch, "repo")
        os.makedirs(os.path.join(self.repo, self.EXP))
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")

    def tearDown(self):
        shutil.rmtree(self.scratch)

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo] + list(args), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def write(self, name, text):
        with open(os.path.join(self.repo, self.EXP, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def prereg(self):
        for name in commit_order_check.PINNED:
            src = os.path.join(ROOT, name)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(self.repo, self.EXP, name))
            else:
                self.write(name, name + "\n")
        self.commit("prereg")

    def results(self):
        self.write("results.json", "{}\n")
        self.write("README.md", "r\n")
        self.commit("results")

    def test_good_order(self):
        self.prereg()
        self.results()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertEqual(problems, [])

    def test_same_commit_detected(self):
        self.prereg_and_results_together()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("same commit" in p for p in problems), problems)

    def prereg_and_results_together(self):
        for name in commit_order_check.PINNED:
            self.write(name, name + "\n")
        self.write("results.json", "{}\n")
        self.commit("both")

    def test_changed_prereg_detected(self):
        self.prereg()
        self.write("PREREG.md", "edited\n")
        self.results()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("PREREG.md" in p for p in problems), problems)

    def test_changed_pinned_code_detected(self):
        self.prereg()
        self.write("auditors.py", "edited\n")
        self.results()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("auditors.py" in p for p in problems), problems)

    def test_results_before_prereg_detected(self):
        self.write("results.json", "{}\n")
        self.commit("results first")
        self.prereg()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(problems)

    def test_missing_results_detected(self):
        self.prereg()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("results.json" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
