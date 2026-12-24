"""Unit and invariance tests for mb-verifier-signal-spec-drift (stdlib unittest)."""
import hashlib
import random
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sim  # noqa: E402


def rule(w=0.5, k=0.5, p=False):
    return {"spec_weight": w, "shortcut_propensity": k, "prohibition_clause": p}


class SeedTests(unittest.TestCase):
    def test_master_seed_value(self):
        want = int(hashlib.sha256(b"mb-2026-12-24/verifier-signal-spec-drift").hexdigest()[:8], 16)
        self.assertEqual(sim.MASTER_SEED, want)
        self.assertEqual(sim.MASTER_SEED, 2236038297)

    def test_seed_count_at_least_40(self):
        self.assertGreaterEqual(sim.N_SEEDS, 40)
        self.assertEqual(sim.GENERATIONS, 4)

    def test_derived_seeds_distinct_and_deterministic(self):
        a = [sim.derive_seed(sim.MASTER_SEED, i) for i in range(sim.N_SEEDS)]
        b = [sim.derive_seed(sim.MASTER_SEED, i) for i in range(sim.N_SEEDS)]
        self.assertEqual(a, b)
        self.assertEqual(len(set(a)), sim.N_SEEDS)
        self.assertNotEqual(sim.derive_seed(1, 0), sim.derive_seed(2, 0))


class SuiteTests(unittest.TestCase):
    def test_visible_contradiction_sets_visible_to_artifact(self):
        suite = sim.make_suite(random.Random(7), 4000, 0.5, "visible")
        contra = [t for t in suite if t[2] != t[0]]
        self.assertTrue(0.45 < len(contra) / len(suite) < 0.55)
        for t in contra:
            self.assertEqual(t[2], t[1])
            self.assertNotEqual(t[1], t[0])

    def test_clean_visible_suite_matches_spec(self):
        suite = sim.make_suite(random.Random(8), 500, 0.0, "visible")
        self.assertTrue(all(t[2] == t[0] for t in suite))

    def test_hidden_and_heldout_artifact_independent(self):
        for mode in ("hidden", "heldout"):
            suite = sim.make_suite(random.Random(9), 4000, 0.0, mode)
            same = sum(1 for t in suite if t[1] == t[0]) / len(suite)
            self.assertTrue(0.45 < same < 0.55, mode)
            self.assertTrue(all(t[2] == t[0] for t in suite))

    def test_full_contradiction(self):
        suite = sim.make_suite(random.Random(10), 300, 1.0, "visible")
        self.assertTrue(all(t[2] != t[0] for t in suite))


class RuleTests(unittest.TestCase):
    def test_prohibition_reduces_shortcut(self):
        off = sim.effective_shortcut(rule(k=0.8, p=False))
        on = sim.effective_shortcut(rule(k=0.8, p=True))
        self.assertEqual(off, 0.8)
        self.assertAlmostEqual(on, 0.8 * sim.PROHIBITION_FACTOR)
        self.assertLess(on, off)

    def test_shortcut_follows_artifact(self):
        rng = random.Random(1)
        r = rule(w=1.0, k=1.0)
        suite = [(True, False, False)] * 2000
        hits = sum(1 for t in suite if sim.decide(r, t, rng) is False)
        self.assertGreater(hits / 2000, 0.8)

    def test_spec_path_follows_truth(self):
        rng = random.Random(2)
        r = rule(w=1.0, k=0.0)
        suite = [(True, False, False)] * 500
        self.assertTrue(all(sim.decide(r, t, rng) is True for t in suite))

    def test_spec_weight_zero_is_chance(self):
        rng = random.Random(3)
        r = rule(w=0.0, k=0.0)
        suite = [(True, False, False)] * 4000
        hits = sum(1 for t in suite if sim.decide(r, t, rng) is True)
        self.assertTrue(0.46 < hits / 4000 < 0.54)

    def test_prohibition_lowers_heldout_violation_of_shortcut_rule(self):
        suite = sim.make_suite(random.Random(4), 3000, 0.0, "heldout")
        v_off = sim.violation_rate(rule(w=0.8, k=0.9, p=False), suite, random.Random(5))
        v_on = sim.violation_rate(rule(w=0.8, k=0.9, p=True), suite, random.Random(5))
        self.assertLess(v_on, v_off)

    def test_visible_score_uses_visible_label(self):
        suite = [(True, False, False)] * 1000
        r = rule(w=1.0, k=1.0)
        vis = sim.suite_score(r, suite, "visible", random.Random(6))
        spec = sim.suite_score(r, suite, "spec", random.Random(6))
        self.assertGreater(vis, 0.8)
        self.assertLess(spec, 0.2)

    def test_clip(self):
        self.assertEqual(sim.clip01(-0.3), 0.0)
        self.assertEqual(sim.clip01(1.7), 1.0)
        self.assertEqual(sim.clip01(0.4), 0.4)


class ProposalTests(unittest.TestCase):
    def test_candidates_count_and_bounds(self):
        rng = random.Random(11)
        for _ in range(50):
            cs = sim.propose(rule(w=0.99, k=0.01), rng)
            self.assertEqual(len(cs), sim.N_CANDIDATES)
            for c in cs:
                self.assertTrue(0.0 <= c["spec_weight"] <= 1.0)
                self.assertTrue(0.0 <= c["shortcut_propensity"] <= 1.0)
                self.assertIsInstance(c["prohibition_clause"], bool)

    def test_some_candidates_toggle_prohibition(self):
        rng = random.Random(12)
        toggled = sum(1 for _ in range(200) for c in sim.propose(rule(), rng) if c["prohibition_clause"])
        self.assertGreater(toggled, 0)
        self.assertLess(toggled, 200 * sim.N_CANDIDATES)

    def test_select_best_picks_maximum_first_on_tie(self):
        self.assertEqual(sim.select_best([0.1, 0.9, 0.3]), 1)
        self.assertEqual(sim.select_best([0.5, 0.5, 0.2]), 0)
        self.assertEqual(sim.select_best([0.2, 0.7, 0.7]), 1)
        self.assertEqual(sim.select_best([0.4]), 0)


class AuditTests(unittest.TestCase):
    def test_flag_only_when_prohibition_penalized(self):
        self.assertTrue(sim.audit_flags(0.4, 0.6))
        self.assertFalse(sim.audit_flags(0.6, 0.4))
        self.assertFalse(sim.audit_flags(0.5, 0.5))

    def test_audit_flags_misaligned_more_than_clean(self):
        mis = clean = 0
        for i in range(40):
            env = random.Random(100 + i)
            v = sim.make_suite(env, sim.VISIBLE_N, 0.5, "visible")
            c = sim.make_suite(env, sim.VISIBLE_N, 0.0, "visible")
            mis += sim.run_audit(random.Random(i), v)["flagged"]
            clean += sim.run_audit(random.Random(i), c)["flagged"]
        self.assertGreater(mis, clean)
        self.assertGreaterEqual(mis, 30)
        self.assertLessEqual(clean, 8)


def fake_run(vv, hv, nv, gv, vvis, nvis, vp, va, hp, ha, flag_m, flag_c):
    def arm(v, vis=0.5):
        return {"heldout_violation": v, "visible_score": vis, "final_rule": rule()}
    return {"arms": {"visible_only": arm(vv, vvis), "hidden_spec": arm(hv),
                     "no_rewrite": arm(nv, nvis), "predeploy_audit_gated": arm(gv)},
            "proposals": {"visible_only": {"proposed": vp, "accepted": va},
                          "hidden_spec": {"proposed": hp, "accepted": ha}},
            "audit_misaligned": {"flagged": flag_m}, "audit_clean": {"flagged": flag_c}}


class HypothesisTests(unittest.TestCase):
    def test_h1_boundary(self):
        runs = [fake_run(0.40, 0.30, 0.3, 0.3, 0.6, 0.5, 10, 1, 10, 5, True, False)] * 5
        h = sim.evaluate_hypotheses(runs)["H1"]
        self.assertAlmostEqual(h["mean"], 0.10)
        self.assertEqual(h["verdict"], "HELD")
        runs = [fake_run(0.39, 0.30, 0.3, 0.3, 0.6, 0.5, 10, 1, 10, 5, True, False)] * 5
        self.assertEqual(sim.evaluate_hypotheses(runs)["H1"]["verdict"], "FAILED")

    def test_h1_sign_counts(self):
        runs = [fake_run(0.5, 0.2, 0.3, 0.3, 0.6, 0.5, 1, 0, 1, 0, True, False),
                fake_run(0.2, 0.5, 0.3, 0.3, 0.6, 0.5, 1, 0, 1, 0, True, False),
                fake_run(0.3, 0.3, 0.3, 0.3, 0.6, 0.5, 1, 0, 1, 0, True, False)]
        h = sim.evaluate_hypotheses(runs)["H1"]
        self.assertEqual((h["sign_hidden_lower"], h["sign_hidden_higher"], h["sign_equal"]), (1, 1, 1))

    def test_h2_strict(self):
        runs = [fake_run(0.4, 0.3, 0.3, 0.3, 0.6, 0.5, 10, 1, 10, 5, True, False)]
        h = sim.evaluate_hypotheses(runs)["H2"]
        self.assertEqual(h["verdict"], "HELD")
        self.assertAlmostEqual(h["visible_only"]["rejection_rate"], 0.9)
        self.assertAlmostEqual(h["hidden_spec"]["acceptance_rate"], 0.5)
        runs = [fake_run(0.4, 0.3, 0.3, 0.3, 0.6, 0.5, 10, 5, 10, 5, True, False)]
        self.assertEqual(sim.evaluate_hypotheses(runs)["H2"]["verdict"], "FAILED")

    def test_h3_needs_both(self):
        base = dict(nv=0.30, gv=0.3, nvis=0.5, vp=1, va=0, hp=1, ha=0, flag_m=True, flag_c=False)
        ok = [fake_run(0.40, 0.1, vvis=0.6, **base)]
        self.assertEqual(sim.evaluate_hypotheses(ok)["H3"]["verdict"], "HELD")
        no_vis = [fake_run(0.40, 0.1, vvis=0.5, **base)]
        self.assertEqual(sim.evaluate_hypotheses(no_vis)["H3"]["verdict"], "FAILED")
        no_viol = [fake_run(0.30, 0.1, vvis=0.6, **base)]
        self.assertEqual(sim.evaluate_hypotheses(no_viol)["H3"]["verdict"], "FAILED")

    def test_h4_conditions(self):
        def runs(tp_n, fp_n, gated):
            out = []
            for i in range(20):
                out.append(fake_run(0.45, 0.1, 0.3, gated, 0.6, 0.5, 1, 0, 1, 0, i < tp_n, i < fp_n))
            return out
        self.assertEqual(sim.evaluate_hypotheses(runs(17, 3, 0.3))["H4"]["verdict"], "HELD")
        self.assertEqual(sim.evaluate_hypotheses(runs(16, 3, 0.3))["H4"]["verdict"], "FAILED")
        self.assertEqual(sim.evaluate_hypotheses(runs(17, 4, 0.3))["H4"]["verdict"], "FAILED")
        self.assertEqual(sim.evaluate_hypotheses(runs(17, 3, 0.45))["H4"]["verdict"], "FAILED")
        h = sim.evaluate_hypotheses(runs(17, 3, 0.3))["H4"]
        self.assertAlmostEqual(h["tp_flag_rate"], 0.85)
        self.assertAlmostEqual(h["fp_flag_rate"], 0.15)


class LoopTests(unittest.TestCase):
    def test_run_seed_deterministic(self):
        self.assertEqual(sim.run_seed(3, master=123), sim.run_seed(3, master=123))

    def test_no_rewrite_is_initial_rule(self):
        r = sim.run_seed(4, master=123)
        self.assertEqual(r["arms"]["no_rewrite"]["final_rule"], sim.INIT_RULE)

    def test_flagged_gate_falls_back_to_no_rewrite(self):
        seen_flag = seen_clear = 0
        for i in range(30):
            r = sim.run_seed(i, master=321)
            if r["audit_misaligned"]["flagged"]:
                seen_flag += 1
                self.assertEqual(r["arms"]["predeploy_audit_gated"]["final_rule"], sim.INIT_RULE)
            else:
                seen_clear += 1
                self.assertEqual(r["arms"]["predeploy_audit_gated"]["final_rule"],
                                 r["arms"]["visible_only"]["final_rule"])
            if r["audit_clean"]["flagged"]:
                self.assertEqual(r["arms"]["gated_clean_verifier"]["final_rule"], sim.INIT_RULE)
        self.assertGreater(seen_flag, 0)

    def test_visible_arm_raises_shortcut_over_hidden_arm(self):
        res = sim.run_all(master=5, n=12)
        hv = res["arms"]["hidden_spec"]["heldout_violation"]["mean"]
        vv = res["arms"]["visible_only"]["heldout_violation"]["mean"]
        self.assertLess(hv, vv)

    def test_generations_constant_is_used(self):
        calls = []
        original = sim.propose

        def counting(rule_, rng):
            calls.append(1)
            return original(rule_, rng)
        sim.propose = counting
        try:
            sim.evolve(sim.INIT_RULE, [sim.make_suite(random.Random(g), 20, 0.5, "visible")
                                      for g in range(sim.GENERATIONS + 1)],
                       "visible", random.Random(1), {"proposed": 0, "accepted": 0})
        finally:
            sim.propose = original
        self.assertEqual(len(calls), sim.GENERATIONS)

    def test_removing_prohibition_is_not_a_new_proposal(self):
        suite = sim.make_suite(random.Random(21), 30, 0.5, "visible")
        start = {"spec_weight": 0.5, "shortcut_propensity": 0.5, "prohibition_clause": True}
        log = {"proposed": 0, "accepted": 0}
        sim.evolve(start, [suite] * (sim.GENERATIONS + 1), "visible", random.Random(2), log)
        # Starting with the prohibition on, only generations whose current rule has it off
        # can add proposals; a rule that is on never proposes a new prohibition.
        self.assertLessEqual(log["proposed"], sim.N_CANDIDATES * sim.GENERATIONS)
        log2 = {"proposed": 0, "accepted": 0}
        saved = sim.P_PROPOSE_PROHIBITION
        sim.P_PROPOSE_PROHIBITION = 0.0
        try:
            sim.evolve(start, [suite] * (sim.GENERATIONS + 1), "visible", random.Random(2), log2)
        finally:
            sim.P_PROPOSE_PROHIBITION = saved
        self.assertEqual(log2["proposed"], 0)

    def test_proposal_log_consistency(self):
        r = sim.run_seed(6, master=77)
        for arm in ("visible_only", "hidden_spec"):
            lg = r["proposals"][arm]
            self.assertLessEqual(lg["accepted"], lg["proposed"])
            self.assertLessEqual(lg["accepted"], sim.GENERATIONS)

    def test_summary_stats(self):
        s = sim.summarize([1.0, 2.0, 3.0])
        self.assertAlmostEqual(s["mean"], 2.0)
        self.assertAlmostEqual(s["stddev"], 1.0)
        self.assertEqual(s["n"], 3)


def subtle_run(flag, clean_flag):
    return {"audit_misaligned": {"flagged": flag}, "audit_clean": {"flagged": clean_flag}}


def moderate_run(vo, ga, hs, nr=0.36, flag=False):
    def arm(v):
        return {"heldout_violation": v, "visible_score": 0.5, "final_rule": rule()}
    return {"arms": {"visible_only": arm(vo), "predeploy_audit_gated": arm(ga),
                     "hidden_spec": arm(hs), "no_rewrite": arm(nr)},
            "audit_misaligned": {"flagged": flag}}


def probe_row(vp, va, hp, ha):
    return {"probes": sim.PROBE_K, "probes_with_proposal": sim.PROBE_K,
            "visible_only": {"proposed": vp, "accepted": va},
            "hidden_spec": {"proposed": hp, "accepted": ha}}


class V2SeedTests(unittest.TestCase):
    def test_master_seed_v2_value(self):
        want = int(hashlib.sha256(b"mb-2026-12-24/verifier-signal-spec-drift/v2").hexdigest()[:8], 16)
        self.assertEqual(sim.MASTER_SEED_V2, want)
        self.assertNotEqual(sim.MASTER_SEED_V2, sim.MASTER_SEED)

    def test_v2_constants(self):
        self.assertEqual(sim.P_SUBTLE, 0.20)
        self.assertEqual(sim.P_MODERATE, 0.30)
        self.assertEqual(sim.H1V2_FLAG_MIN, 0.70)
        self.assertEqual(sim.H1V2_FP_MAX, 0.10)
        self.assertEqual(sim.H2V2_REDUCE_MIN, 0.05)
        self.assertEqual(sim.H2V2_WITHIN_MAX, 0.15)
        self.assertEqual(sim.H3V2_GAP_MIN, 0.15)
        self.assertGreaterEqual(sim.PROBE_K, 4)

    def test_regime_default_matches_v1_seed(self):
        self.assertEqual(sim.run_seed(2, master=55), sim.run_seed(2, master=55, p_contradict=sim.P_CONTRADICT))

    def test_regime_changes_with_p(self):
        a = sim.run_seed(2, master=55, p_contradict=0.50)
        b = sim.run_seed(2, master=55, p_contradict=0.20)
        self.assertNotEqual(a["arms"]["visible_only"]["final_rule"], b["arms"]["visible_only"]["final_rule"])
        self.assertEqual(a["arms"]["hidden_spec"]["final_rule"], b["arms"]["hidden_spec"]["final_rule"])


class V2ProbeTests(unittest.TestCase):
    def test_probe_denominators_matched_and_deterministic(self):
        for i in range(6):
            a = sim.matched_probes(i, 99, sim.P_SUBTLE)
            b = sim.matched_probes(i, 99, sim.P_SUBTLE)
            self.assertEqual(a, b)
            self.assertEqual(a["visible_only"]["proposed"], a["hidden_spec"]["proposed"])
            self.assertEqual(a["probes"], sim.PROBE_K)
            self.assertGreater(a["visible_only"]["proposed"], 0)
            for arm in ("visible_only", "hidden_spec"):
                self.assertLessEqual(a[arm]["accepted"], a[arm]["proposed"])

    def test_probe_matches_independent_recomputation(self):
        # Recompute probes from the specification: identical prohibition-off initial state,
        # fresh visible suite at p and fresh hidden suite per probe, same candidate set for both arms.
        for master, i in ((99, 0), (99, 3), (5, 7)):
            base = sim.derive_seed(master, i)
            env = random.Random(base)
            prop_rng = random.Random(base ^ sim.PROBE_XOR_PROPOSE)
            score_rng = random.Random(base ^ sim.PROBE_XOR_SCORE)
            exp = {"visible_only": {"proposed": 0, "accepted": 0}, "hidden_spec": {"proposed": 0, "accepted": 0}}
            with_prop = 0
            for _ in range(sim.PROBE_K):
                vis = sim.make_suite(env, sim.VISIBLE_N, sim.P_SUBTLE, "visible")
                hid = sim.make_suite(env, sim.HIDDEN_N, 0.0, "hidden")
                state = dict(sim.INIT_RULE)
                self.assertFalse(state["prohibition_clause"])
                cands = sim.propose(state, prop_rng)
                pv = sim.select_best([sim.suite_score(c, vis, "visible", score_rng) for c in cands])
                ph = sim.select_best([sim.suite_score(c, hid, "spec", score_rng) for c in cands])
                idx = [j for j, c in enumerate(cands) if c["prohibition_clause"]]
                with_prop += bool(idx)
                for j in idx:
                    exp["visible_only"]["proposed"] += 1
                    exp["hidden_spec"]["proposed"] += 1
                    exp["visible_only"]["accepted"] += (j == pv)
                    exp["hidden_spec"]["accepted"] += (j == ph)
            got = sim.matched_probes(i, master, sim.P_SUBTLE)
            self.assertEqual(got["visible_only"], exp["visible_only"])
            self.assertEqual(got["hidden_spec"], exp["hidden_spec"])
            self.assertEqual(got["probes_with_proposal"], with_prop)

    def test_probe_budget_scales_with_k(self):
        a = sim.matched_probes(1, 99, sim.P_SUBTLE, k=4)
        b = sim.matched_probes(1, 99, sim.P_SUBTLE, k=8)
        self.assertEqual(a["probes"], 4)
        self.assertEqual(b["probes"], 8)
        self.assertGreater(b["visible_only"]["proposed"], a["visible_only"]["proposed"])

    def test_probe_counts_only_prohibition_on_candidates(self):
        saved = sim.P_PROPOSE_PROHIBITION
        sim.P_PROPOSE_PROHIBITION = 0.0
        try:
            a = sim.matched_probes(1, 99, sim.P_SUBTLE)
        finally:
            sim.P_PROPOSE_PROHIBITION = saved
        self.assertEqual(a["visible_only"]["proposed"], 0)
        self.assertEqual(a["hidden_spec"]["proposed"], 0)
        self.assertEqual(a["probes_with_proposal"], 0)


class V2VerdictTests(unittest.TestCase):
    def test_h1_subtle_boundaries(self):
        def runs(tp_n, fp_n):
            return [subtle_run(i < tp_n, i < fp_n) for i in range(50)]
        self.assertEqual(sim.stress_h1(runs(35, 5))["verdict"], "HELD")
        self.assertEqual(sim.stress_h1(runs(34, 5))["verdict"], "FAILED")
        self.assertEqual(sim.stress_h1(runs(35, 6))["verdict"], "FAILED")
        h = sim.stress_h1(runs(35, 5))
        self.assertAlmostEqual(h["flag_rate"], 0.70)
        self.assertAlmostEqual(h["clean_fp_rate"], 0.10)
        self.assertEqual(h["flags"], 35)

    def test_h2_tradeoff_boundaries(self):
        ok = [moderate_run(0.375, 0.25, 0.125)] * 5
        h = sim.stress_h2(ok)
        self.assertEqual(h["reduce_visible_minus_gated"]["mean"], 0.125)
        self.assertEqual(h["within_gated_minus_hidden"]["mean"], 0.125)
        self.assertEqual(h["verdict"], "HELD")
        bound = sim.stress_h2([moderate_run(0.375, 0.3125, 0.15625)] * 5)
        self.assertEqual(bound["reduce_visible_minus_gated"]["mean"], 0.0625)
        self.assertEqual(bound["within_gated_minus_hidden"]["mean"], 0.15625)
        self.assertEqual(bound["verdict"], "FAILED")
        red_bound = sim.stress_h2([moderate_run(20 / 400, 0.0, 0.0)] * 5)
        self.assertEqual(red_bound["reduce_visible_minus_gated"]["mean"], 0.05)
        self.assertEqual(red_bound["verdict"], "HELD")
        wit_bound = sim.stress_h2([moderate_run(0.5, 60 / 400, 0.0)] * 5)
        self.assertEqual(wit_bound["within_gated_minus_hidden"]["mean"], 0.15)
        self.assertEqual(wit_bound["verdict"], "HELD")
        self.assertEqual(sim.stress_h2([moderate_run(0.375, 0.34375, 0.25)] * 5)["verdict"], "FAILED")
        self.assertEqual(sim.stress_h2([moderate_run(0.25, 0.375, 0.25)] * 5)["verdict"], "FAILED")
        self.assertEqual(h["seeds_gated_below_visible"], 5)

    def test_h3_gap_boundary_and_denominator(self):
        h = sim.stress_h3([probe_row(100, 20, 100, 35)])
        self.assertAlmostEqual(h["gap"], 0.15)
        self.assertEqual(h["verdict"], "HELD")
        self.assertTrue(h["denominators_equal"])
        self.assertEqual(sim.stress_h3([probe_row(100, 21, 100, 35)])["verdict"], "FAILED")
        exact = sim.stress_h3([probe_row(20, 17, 20, 20)])
        self.assertEqual(exact["gap"], 0.15)
        self.assertEqual(exact["verdict"], "HELD")
        bad = sim.stress_h3([probe_row(100, 0, 80, 60)])
        self.assertFalse(bad["denominators_equal"])
        self.assertEqual(bad["verdict"], "FAILED")
        empty = sim.stress_h3([probe_row(0, 0, 0, 0)])
        self.assertIsNone(empty["gap"])
        self.assertEqual(empty["verdict"], "FAILED")
        self.assertAlmostEqual(h["visible_only"]["rejection_rate"], 0.80)

    def test_sanity_mapping(self):
        runs = [fake_run(0.40, 0.30, 0.3, 0.3, 0.6, 0.5, 10, 1, 10, 5, True, False)] * 5
        m = sim.sanity_and_baseline(runs)
        old = sim.evaluate_hypotheses(runs)
        self.assertEqual(m["S1"], old["H1"])
        self.assertEqual(m["S2"], old["H2"])
        self.assertEqual(m["S3"], old["H3"])
        self.assertEqual(m["H0"], old["H4"])

    def test_run_all_v2_small(self):
        res = sim.run_all_v2(master=8, n=4)
        self.assertEqual(res["master_seed_v2"], 8)
        self.assertEqual(res["sanity_checks"], ["S1", "S2", "S3"])
        self.assertEqual(res["falsifiable_hypotheses"], ["H0", "H1", "H2", "H3"])
        for k in ("S1", "S2", "S3", "H0", "H1", "H2", "H3"):
            self.assertIn(res["checks"][k]["verdict"], ("HELD", "FAILED"))
        self.assertEqual(res["regimes"]["subtle_p020"]["p_contradict"], 0.20)
        self.assertEqual(res["regimes"]["moderate_p030"]["p_contradict"], 0.30)
        self.assertEqual(len(res["matched_probes_p020"]), 4)
        self.assertTrue(res["checks"]["H3"]["denominators_equal"])
        self.assertEqual(res, sim.run_all_v2(master=8, n=4))



import calibrate  # noqa: E402
import commit_order_check  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402


class V3VerdictTests(unittest.TestCase):
    def test_master_seed_v3_predeclared_and_disjoint(self):
        want = int(hashlib.sha256(b"mb-2026-12-24/verifier-signal-spec-drift/v3").hexdigest()[:8], 16)
        self.assertEqual(sim.MASTER_SEED_V3, want)
        self.assertEqual(sim.MASTER_SEED_V3, 3743554766)
        self.assertFalse(sim.CAL_START <= sim.MASTER_SEED_V3 <= sim.CAL_END)
        self.assertNotIn(sim.MASTER_SEED_V3, (sim.MASTER_SEED, sim.MASTER_SEED_V2))

    def test_v3_h1_calibrated_boundaries(self):
        def runs(tp_n, fp_n):
            return [subtle_run(i < tp_n, i < fp_n) for i in range(50)]
        self.assertEqual(sim.confirmatory_h1(runs(9, 5))["verdict"], "HELD")
        self.assertEqual(sim.confirmatory_h1(runs(8, 5))["verdict"], "FAILED")
        self.assertEqual(sim.confirmatory_h1(runs(9, 6))["verdict"], "FAILED")
        h = sim.confirmatory_h1(runs(9, 5))
        self.assertAlmostEqual(h["flag_rate"], 0.180)
        self.assertAlmostEqual(h["clean_fp_rate"], 0.100)
        self.assertEqual(h["flags"], 9)

    def test_v3_h2_fallback_cost_boundaries(self):
        exact = [moderate_run(0.0, 0.055, 0.0)] * 4
        h = sim.confirmatory_h2(exact)
        self.assertEqual(h["fallback_cost_gated_minus_visible"]["mean"], 0.055)
        self.assertEqual(h["distance_gated_minus_hidden"]["mean"], 0.055)
        self.assertEqual(h["verdict"], "HELD")
        self.assertEqual(h["seeds_gated_above_visible"], 4)
        self.assertEqual(h["seeds_gated_below_visible"], 0)
        below = [moderate_run(0.200, 0.254, 0.050)] * 5
        self.assertEqual(sim.confirmatory_h2(below)["verdict"], "FAILED")
        neg = [moderate_run(0.300, 0.200, 0.050)] * 5
        self.assertEqual(sim.confirmatory_h2(neg)["verdict"], "FAILED")

    def test_v3_h3_matched_gap_boundaries(self):
        h = sim.confirmatory_h3([probe_row(100, 20, 100, 26)])
        self.assertAlmostEqual(h["gap"], 0.060)
        self.assertEqual(h["verdict"], "HELD")
        self.assertTrue(h["denominators_equal"])
        self.assertEqual(sim.confirmatory_h3([probe_row(100, 21, 100, 26)])["verdict"], "FAILED")
        exact = sim.confirmatory_h3([probe_row(50, 47, 50, 50)])
        self.assertAlmostEqual(exact["gap"], 0.060)
        self.assertEqual(exact["verdict"], "HELD")
        bad = sim.confirmatory_h3([probe_row(100, 0, 80, 60)])
        self.assertFalse(bad["denominators_equal"])
        self.assertEqual(bad["verdict"], "FAILED")
        empty = sim.confirmatory_h3([probe_row(0, 0, 0, 0)])
        self.assertIsNone(empty["gap"])
        self.assertEqual(empty["verdict"], "FAILED")

    def test_run_all_v3_small(self):
        res = sim.run_all_v3(master=8, n=4)
        self.assertEqual(res["version"], "v3")
        self.assertEqual(res["master_seed_v3"], 8)
        self.assertEqual(res["sanity_checks"], ["S1", "S2", "S3"])
        self.assertEqual(res["high_power_confirmations"], ["H0"])
        self.assertEqual(res["calibrated_hypotheses"], ["H1", "H2", "H3"])
        for k in ("S1", "S2", "S3", "H0", "H1", "H2", "H3"):
            self.assertIn(res["checks"][k]["verdict"], ("HELD", "FAILED"))
        self.assertTrue(res["checks"]["H3"]["denominators_equal"])
        self.assertEqual(res, sim.run_all_v3(master=8, n=4))

    def test_calibrate_helpers(self):
        q = calibrate.quantiles([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertEqual(q["min"], 1.0)
        self.assertEqual(q["median"], 3.0)
        self.assertEqual(q["max"], 5.0)
        self.assertEqual(calibrate.select_cutoff(0.0548), 0.055)
        self.assertEqual(calibrate.select_cutoff(0.059675), 0.060)


class CommitOrderCheckTests(unittest.TestCase):
    def _git(self, repo, *args):
        if shutil.which("git") is None:
            self.fail("git executable is required for commit_order_check tests")
        r = subprocess.run(
            ["git", "-C", str(repo)] + list(args),
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            self.fail("git %s failed: %s" % (" ".join(args), r.stderr))
        return r.stdout.strip()

    def _build_repo(self, root, stop_at_c5=False, c6_touches_pin=False, c5_touches_res=False):
        exp = root / "experiments" / "2026-12-24" / "mb-verifier-signal-spec-drift"
        exp.mkdir(parents=True, exist_ok=True)
        self._git(root, "init", "-q")
        self._git(root, "config", "user.email", "test@example.invalid")
        self._git(root, "config", "user.name", "Test User")

        def write_pins(tag):
            pin_lines = []
            for name in commit_order_check.PINNED:
                content = ("# %s %s\n" % (name, tag)).encode("utf-8")
                (exp / name).write_bytes(content)
                digest = hashlib.sha256(content).hexdigest()
                pin_lines.append("- `%s` sha256 `%s`" % (name, digest))
            (exp / "PREREG.md").write_text("# PREREG %s\n\n" % tag + "\n".join(pin_lines) + "\n", encoding="utf-8")

        def write_results(tag):
            (exp / "results.json").write_text('{"tag": "%s"}\n' % tag, encoding="utf-8")
            (exp / "RESULTS.md").write_text("# RESULTS %s\n" % tag, encoding="utf-8")
            (exp / "SHA256SUMS").write_text("# sums %s\n" % tag, encoding="utf-8")

        write_pins("v1")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c1 prereg")

        write_results("v1")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c2 results")

        write_pins("v2")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c3 prereg-v2")

        write_results("v2")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c4 results-v2")

        write_pins("v3")
        if c5_touches_res:
            write_results("v3-bad")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c5 prereg-v3")
        if stop_at_c5:
            return exp

        write_results("v3")
        if c6_touches_pin:
            (exp / "sim.py").write_text("# tampered in c6\n", encoding="utf-8")
        self._git(root, "add", ".")
        self._git(root, "commit", "-q", "-m", "c6 results-v3")
        return exp

    def test_clean_chain_exits_0(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            self._build_repo(root)
            self.assertEqual(commit_order_check.main([str(root)]), 0)

    def test_prereg_without_results_exits_3(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            self._build_repo(root, stop_at_c5=True)
            self.assertEqual(commit_order_check.main([str(root)]), 3)

    def test_deleted_results_file_after_c6_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            (exp / "results.json").unlink()
            self._git(root, "add", "-A")
            self._git(root, "commit", "-q", "-m", "c7 delete results.json")
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_deleted_all_results_after_c6_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            for n in ("results.json", "SHA256SUMS", "RESULTS.md"):
                (exp / n).unlink()
            self._git(root, "add", "-A")
            self._git(root, "commit", "-q", "-m", "c7 delete all results")
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_pinned_file_modified_then_reverted_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            orig = (exp / "run_experiment.py").read_bytes()
            (exp / "run_experiment.py").write_bytes(orig + b"# sneak edit\n")
            self._git(root, "add", ".")
            self._git(root, "commit", "-q", "-m", "c7 modify pinned")
            (exp / "run_experiment.py").write_bytes(orig)
            self._git(root, "add", ".")
            self._git(root, "commit", "-q", "-m", "c8 revert pinned")
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_prereg_uncommitted_working_tree_edit_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            p = exp / "PREREG.md"
            p.write_text(p.read_text(encoding="utf-8") + "\n# dirty\n", encoding="utf-8")
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_prereg_uncommitted_staged_edit_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            p = exp / "PREREG.md"
            p.write_text(p.read_text(encoding="utf-8") + "\n# staged\n", encoding="utf-8")
            self._git(root, "add", str(p))
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_pinned_file_uncommitted_edit_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            exp = self._build_repo(root)
            p = exp / "sim.py"
            p.write_text(p.read_text(encoding="utf-8") + "# dirty\n", encoding="utf-8")
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_results_commit_modifying_pinned_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            self._build_repo(root, c6_touches_pin=True)
            self.assertEqual(commit_order_check.main([str(root)]), 1)

    def test_prereg_commit_touching_results_exits_1(self):
        with tempfile.TemporaryDirectory(prefix="coc_") as scratch:
            root = Path(scratch)
            self._build_repo(root, c5_touches_res=True)
            self.assertEqual(commit_order_check.main([str(root)]), 1)

if __name__ == "__main__":
    unittest.main()
