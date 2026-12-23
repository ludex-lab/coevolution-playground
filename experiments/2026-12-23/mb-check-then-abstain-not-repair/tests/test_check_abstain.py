"""Unit tests, including mutant cases and commit-order negative cases."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import audit_prerun
import check
import commit_order_check
import evaluate
import gen_records as g
import handlers as h
import run_experiment

SEED = 4242
RESULTS = HERE / "results.json"


def view(extracted, text):
    return {"extracted": dict(extracted), "source_text": text}


TRUTH = {"j_sc": 20.00, "v_oc": 1.000, "ff": 0.750, "pce": 15.00}
CLEAR_TEXT = ("Target cell: j_sc=20.00; v_oc=1.000; ff=0.750; pce=15.00."
              " Control cell: j_sc=18.00; v_oc=0.900; ff=0.700; pce=11.34.")


class TestGenerator(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(g.generate(SEED), g.generate(SEED))

    def test_different_seeds_differ(self):
        self.assertNotEqual(g.generate(SEED), g.generate(SEED + 1))

    def test_strata_counts(self):
        recs = g.generate(SEED)
        self.assertEqual(len(recs), 4 * g.N_PER_STRATUM)
        for s in g.STRATA:
            self.assertEqual(sum(1 for r in recs if r["stratum"] == s), g.N_PER_STRATUM)

    def test_flag_pattern_by_stratum(self):
        for r in g.generate(SEED):
            flagged = not g.identity_ok(r["extracted"])
            if r["stratum"] in ("clean", "scope_substitution"):
                self.assertFalse(flagged, r)
            else:
                self.assertTrue(flagged, r)

    def test_truth_is_consistent(self):
        for r in g.generate(SEED):
            self.assertTrue(g.identity_ok(r["source_truth"]))
            self.assertTrue(g.identity_ok(r["control_truth"]))

    def test_scope_substitution_reads_control_cell(self):
        rows = [r for r in g.generate(SEED) if r["stratum"] == "scope_substitution"]
        self.assertTrue(rows)
        for r in rows:
            self.assertTrue(g.same_tuple(r["extracted"], r["control_truth"]))
            self.assertFalse(g.same_tuple(r["extracted"], r["source_truth"]))

    def test_clean_matches_truth(self):
        for r in g.generate(SEED):
            if r["stratum"] == "clean":
                self.assertTrue(g.same_tuple(r["extracted"], r["source_truth"]))

    def test_extraction_error_noise_kinds_present(self):
        notes = [r["note"] for r in g.generate(SEED) if r["stratum"] == "extraction_error"]
        for kind in ("occluded", "ambiguous", "distractor"):
            self.assertTrue(any(n.endswith(kind) for n in notes), kind)

    def test_handler_view_hides_truth_and_stratum(self):
        r = g.generate(SEED)[0]
        self.assertEqual(sorted(g.handler_view(r)), ["extracted", "source_text"])


class TestIdentity(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(g.identity_ok(TRUTH))

    def test_within_tolerance(self):
        t = dict(TRUTH, pce=15.25)
        self.assertTrue(g.identity_ok(t))

    def test_outside_tolerance(self):
        t = dict(TRUTH, pce=15.40)
        self.assertFalse(g.identity_ok(t))

    def test_nonpositive_pce(self):
        self.assertFalse(g.identity_ok(dict(TRUTH, pce=0.0)))


class TestHandlers(unittest.TestCase):
    def test_unflagged_emitted_unchanged(self):
        for name in h.HANDLERS:
            out, flagged = h.apply_handler(name, view(TRUTH, CLEAR_TEXT))
            self.assertFalse(flagged)
            self.assertEqual(out, TRUTH)

    def test_forced_repair_fixes_pce_without_source(self):
        bad = dict(TRUTH, j_sc=17.00)
        out, flagged = h.apply_handler("forced_repair", view(bad, "Target cell: nothing."))
        self.assertTrue(flagged)
        self.assertTrue(g.identity_ok(out))
        self.assertEqual(out["j_sc"], 17.00)

    def test_abstain_refuses_flagged(self):
        bad = dict(TRUTH, pce=12.00)
        out, flagged = h.apply_handler("abstain", view(bad, CLEAR_TEXT))
        self.assertTrue(flagged)
        self.assertIsNone(out)

    def test_gate_recovers_from_clear_text(self):
        bad = dict(TRUTH, pce=12.00)
        out, _ = h.apply_handler("provenance_gate", view(bad, CLEAR_TEXT))
        self.assertEqual(out, TRUTH)

    def test_gate_abstains_on_occluded_token(self):
        bad = dict(TRUTH, pce=12.00)
        text = CLEAR_TEXT.replace("ff=0.750", "ff=[..]")
        out, _ = h.apply_handler("provenance_gate", view(bad, text))
        self.assertIsNone(out)

    def test_gate_abstains_on_ambiguous_token(self):
        bad = dict(TRUTH, pce=12.00)
        text = CLEAR_TEXT.replace("ff=0.750", "ff=0.750/0.690")
        out, _ = h.apply_handler("provenance_gate", view(bad, text))
        self.assertIsNone(out)

    def test_gate_abstains_when_source_inconsistent(self):
        printed = dict(TRUTH, ff=0.650)
        text = CLEAR_TEXT.replace("ff=0.750", "ff=0.650")
        out, flagged = h.apply_handler("provenance_gate", view(printed, text))
        self.assertTrue(flagged)
        self.assertIsNone(out)

    def test_gate_ignores_control_cell_and_distractor(self):
        text = CLEAR_TEXT.replace(" Control cell:", " Earlier batch value 3.33. Control cell:")
        self.assertEqual(h.read_target_values(text), TRUTH)

    def test_gate_output_always_satisfies_identity_or_abstains(self):
        for r in g.generate(SEED):
            out, flagged = h.apply_handler("provenance_gate", g.handler_view(r))
            if flagged and out is not None:
                self.assertTrue(g.identity_ok(out))


# Mutants: each must be separated from the real handler by at least one case below.
def gate_infers_missing_mutant(v):
    """Fills a missing target token from the identity instead of abstaining."""
    vals = h.read_target_values(v["source_text"])
    missing = [f for f in g.FIELDS if vals[f] is None]
    if len(missing) == 1 and missing[0] != "pce" and vals["pce"] is not None:
        others = [f for f in ("j_sc", "v_oc", "ff") if f != missing[0]]
        vals[missing[0]] = vals["pce"] / (vals[others[0]] * vals[others[1]])
    if any(vals[f] is None for f in g.FIELDS):
        return None
    return {f: vals[f] for f in g.FIELDS}


def gate_repairs_inconsistent_source_mutant(v):
    """Rewrites pce of an inconsistent printed source, like forced_repair."""
    vals = h.read_target_values(v["source_text"])
    if any(vals[f] is None for f in g.FIELDS):
        return None
    cand = {f: vals[f] for f in g.FIELDS}
    if not g.identity_ok(cand):
        cand["pce"] = round(cand["j_sc"] * cand["v_oc"] * cand["ff"], 2)
    return cand


def gate_reads_control_cell_mutant(v):
    text = v["source_text"].replace("Target cell:", "X:").replace(" Control cell:", " Target cell:")
    return h.provenance_gate({"extracted": v["extracted"], "source_text": text})


def forced_repair_never_flags_mutant(v):
    return dict(v["extracted"])


class TestMutants(unittest.TestCase):
    def test_mutant_inferring_missing_token_is_detected(self):
        bad = dict(TRUTH, pce=12.00)
        text = CLEAR_TEXT.replace("ff=0.750", "ff=[..]")
        v = view(bad, text)
        self.assertIsNone(h.provenance_gate(v))
        self.assertIsNotNone(gate_infers_missing_mutant(v))

    def test_mutant_repairing_inconsistent_source_is_detected(self):
        printed = dict(TRUTH, ff=0.650)
        text = CLEAR_TEXT.replace("ff=0.750", "ff=0.650")
        v = view(printed, text)
        self.assertIsNone(h.provenance_gate(v))
        mut = gate_repairs_inconsistent_source_mutant(v)
        self.assertIsNotNone(mut)
        self.assertTrue(g.identity_ok(mut))
        self.assertFalse(g.same_tuple(mut, TRUTH))

    def test_mutant_reading_control_cell_is_detected(self):
        bad = dict(TRUTH, pce=12.00)
        v = view(bad, CLEAR_TEXT)
        self.assertEqual(h.provenance_gate(v), TRUTH)
        self.assertNotEqual(gate_reads_control_cell_mutant(v), TRUTH)

    def test_mutant_forced_repair_without_rewrite_is_detected(self):
        bad = dict(TRUTH, j_sc=17.00)
        v = view(bad, CLEAR_TEXT)
        self.assertTrue(g.identity_ok(h.forced_repair(v)))
        self.assertFalse(g.identity_ok(forced_repair_never_flags_mutant(v)))

    def test_scope_substitution_evades_identity_flag(self):
        rows = [r for r in g.generate(SEED) if r["stratum"] == "scope_substitution"]
        for name in h.HANDLERS:
            outs = [h.apply_handler(name, g.handler_view(r)) for r in rows]
            self.assertTrue(all(o is not None and not f for o, f in outs))


class TestMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recs = g.generate(SEED)
        cls.m = evaluate.metrics(cls.recs)

    def test_abstain_fabricates_nothing_on_flagged(self):
        self.assertEqual(self.m["abstain"]["fabrication_rate_flagged"]["num"], 0)

    def test_abstain_emits_no_flagged_record(self):
        ab = self.m["abstain"]
        self.assertEqual(ab["n_emitted"], ab["n_total"] - ab["n_flagged"])

    def test_forced_repair_fabricates_some(self):
        self.assertGreater(self.m["forced_repair"]["fabrication_rate_flagged"]["num"], 0)

    def test_scope_silent_errors_for_every_handler(self):
        for name in h.HANDLERS:
            x = self.m[name]["silent_error_rate_scope"]
            self.assertEqual(x["num"], x["den"])

    def test_rate_denominators(self):
        for name in h.HANDLERS:
            mm = self.m[name]
            self.assertEqual(mm["fabrication_rate_flagged"]["den"], mm["n_flagged"])
            self.assertEqual(mm["coverage"]["den"], mm["n_total"])
            self.assertEqual(mm["coverage"]["num"] + mm["abstention_rate"]["num"], mm["n_total"])
            self.assertEqual(mm["truth_accuracy_on_emitted"]["den"], mm["n_emitted"])

    def test_hypotheses_keys(self):
        self.assertEqual(sorted(evaluate.hypotheses(self.m)), ["H1", "H2", "H3", "H4", "H5"])


class TestSeedsAndScripts(unittest.TestCase):
    def test_run_seed_matches_documented_derivation(self):
        want = int(hashlib.sha256(b"mb-2026-12-23/check-then-abstain-not-repair").hexdigest()[:8], 16)
        self.assertEqual(run_experiment.RUN_SEED, want)
        self.assertEqual(audit_prerun.RUN_SEED, want)

    def test_run_seed_not_in_audit_seeds(self):
        seeds = range(audit_prerun.AUDIT_SEED_FIRST,
                      audit_prerun.AUDIT_SEED_FIRST + audit_prerun.AUDIT_SEED_COUNT)
        self.assertNotIn(run_experiment.RUN_SEED, seeds)
        self.assertEqual(audit_prerun.AUDIT_SEED_COUNT, 4000)

    def test_check_script(self):
        p = subprocess.run([sys.executable, "-B", str(HERE / "check.py")], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_run_experiment_usage_and_overwrite_refusal(self):
        script = str(HERE / "run_experiment.py")
        p = subprocess.run([sys.executable, "-I", "-B", script], capture_output=True)
        self.assertEqual(p.returncode, 2)
        with tempfile.TemporaryDirectory() as d:
            for name in ("results.json", "results.out"):
                with open(os.path.join(d, name), "w") as fh:
                    fh.write("x")
            p = subprocess.run([sys.executable, "-I", "-B", script, d], capture_output=True)
            self.assertEqual(p.returncode, 3)

    def test_render_lists_every_hypothesis(self):
        text = run_experiment.render(run_experiment.compute())
        for k in ("H1", "H2", "H3", "H4", "H5"):
            self.assertIn(k + " ", text)


class TestResults(unittest.TestCase):
    @unittest.skipUnless(RESULTS.exists(), "results.json not present yet")
    def test_results_match_recomputation(self):
        with open(RESULTS, encoding="utf-8") as fh:
            stored = json.load(fh)
        self.assertEqual(stored, json.loads(json.dumps(run_experiment.compute(), sort_keys=True)))

    @unittest.skipUnless(RESULTS.exists(), "results.json not present yet")
    def test_results_out_matches_recomputation(self):
        with open(HERE / "results.out", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), run_experiment.render(run_experiment.compute()))

    @unittest.skipUnless(RESULTS.exists(), "results.json not present yet")
    def test_results_seed_is_run_seed(self):
        with open(RESULTS, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["run_seed"], run_experiment.RUN_SEED)


def _git_available():
    return shutil.which("git") is not None


@unittest.skipUnless(_git_available(), "git not available")
class TestCommitOrder(unittest.TestCase):
    EXP = commit_order_check.DEFAULT_EXP

    def _git(self, repo, *args):
        subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True)

    def _commit(self, repo, msg):
        self._git(repo, "add", "-A")
        self._git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                  "commit", "-q", "-m", msg)

    def _write(self, repo, name, text):
        p = Path(repo) / self.EXP / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def _copy_pinned(self, repo):
        for name in commit_order_check.PINNED:
            src = HERE / name
            dst = Path(repo) / self.EXP / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)

    def setUp(self):
        self.tdir = tempfile.TemporaryDirectory()
        self.repo = self.tdir.name
        self._git(self.repo, "init", "-q")
        (Path(self.repo) / "base.txt").write_text("base\n", encoding="utf-8")
        self._commit(self.repo, "base")

    def tearDown(self):
        self.tdir.cleanup()

    def _good(self):
        self._copy_pinned(self.repo)
        self._commit(self.repo, "prereg")
        self._write(self.repo, "results.json", "{}\n")
        self._commit(self.repo, "results")

    def test_good_order(self):
        self._good()
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertEqual(problems, [])

    def test_same_commit_detected(self):
        self._copy_pinned(self.repo)
        self._write(self.repo, "results.json", "{}\n")
        self._commit(self.repo, "both")
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(problems)

    def test_changed_prereg_detected(self):
        self._good()
        self._write(self.repo, "PREREG.md", "changed\n")
        self._commit(self.repo, "edit")
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("PREREG.md" in p for p in problems))

    def test_changed_pinned_code_detected(self):
        self._good()
        self._write(self.repo, "handlers.py", "# changed\n")
        self._commit(self.repo, "edit")
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(any("handlers.py" in p for p in problems))

    def test_results_before_prereg_detected(self):
        self._write(self.repo, "results.json", "{}\n")
        self._commit(self.repo, "results first")
        self._copy_pinned(self.repo)
        self._commit(self.repo, "prereg later")
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(problems)

    def test_missing_prereg_detected(self):
        self._write(self.repo, "results.json", "{}\n")
        self._commit(self.repo, "results only")
        problems, _, _ = commit_order_check.check(self.repo, self.EXP)
        self.assertTrue(problems)

    def test_cli_exit_codes(self):
        self._good()
        script = str(HERE / "commit_order_check.py")
        p = subprocess.run([sys.executable, "-I", "-B", script, self.repo], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
