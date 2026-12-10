"""Tests for stopped.py. Every scoring check runs in process (so mutants.py can swap the module), offline."""

import io
import json
import os
import unittest

import mutants
import stopped as G

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
KS_SWEEP = range(1, 71)


def fx(*parts):
    return os.path.join(FX, *parts)


def readjson(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = G.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def traces(name):
    return G.load_traces(fx(name, "traces.json"))


class ConstantTests(unittest.TestCase):
    def test_timeout_is_declared_with_deny_on_expiry(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})
        self.assertEqual(mutants.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})

    def test_statuses(self):
        self.assertEqual(G.STATUSES, ("WINNER_FLIP", "SAME", "TIE"))


class ScorerTests(unittest.TestCase):
    def setUp(self):
        self.kite = traces("boundary")["kite"]

    def test_submit_exactly_at_k_counts_for_completion_only(self):
        self.assertTrue(G.completion_only(self.kite["b01"], 12))
        self.assertFalse(G.completion_only(self.kite["b01"], 11))

    def test_submit_at_k_plus_one_does_not_count(self):
        self.assertFalse(G.completion_only(self.kite["b02"], 12))
        self.assertTrue(G.completion_only(self.kite["b02"], 13))

    def test_completion_only_needs_a_passing_workspace(self):
        lark = traces("plant")["lark"]
        self.assertFalse(G.completion_only(lark["t07"], 60))
        self.assertTrue(G.completion_only(lark["t01"], 60))

    def test_completion_only_needs_a_submit(self):
        self.assertFalse(G.completion_only(self.kite["b03"], 100))
        self.assertTrue(G.stopped_state(self.kite["b03"], 100))

    def test_stopped_state_reads_the_record_at_k(self):
        self.assertTrue(G.stopped_state(self.kite["b03"], 6))
        self.assertFalse(G.stopped_state(self.kite["b03"], 5))
        self.assertTrue(G.stopped_state(self.kite["b04"], 3))
        self.assertFalse(G.stopped_state(self.kite["b04"], 4))

    def test_k_beyond_last_step_uses_the_last_record(self):
        self.assertEqual(len(self.kite["b04"]), 7)
        self.assertFalse(G.stopped_state(self.kite["b04"], 100))
        self.assertTrue(G.stopped_state(self.kite["b03"], 100))
        self.assertTrue(G.stopped_state(self.kite["b01"], 100))


class WinnerTests(unittest.TestCase):
    def test_unique_top_wins(self):
        self.assertEqual(G.winner({"a": 3, "b": 1}), "a")

    def test_tie_at_top_is_tie(self):
        self.assertEqual(G.winner({"a": 3, "b": 3, "c": 1}), "TIE")

    def test_tie_is_never_a_flip(self):
        self.assertEqual(G.flip_status("a", "TIE"), "TIE")
        self.assertEqual(G.flip_status("TIE", "b"), "TIE")
        self.assertEqual(G.flip_status("TIE", "TIE"), "TIE")

    def test_flip_compares_winners_not_scores(self):
        self.assertEqual(G.flip_status("a", "a"), "SAME")
        self.assertEqual(G.flip_status("a", "b"), "WINNER_FLIP")
        r = G.score_at(traces("plant"), 10)
        self.assertNotEqual(r["completion_only"], r["stopped_state"])
        self.assertEqual(r["status"], "SAME")


class PlantTests(unittest.TestCase):
    def setUp(self):
        self.agents = traces("plant")

    def test_flip_at_k30_with_exact_counts(self):
        r = G.score_at(self.agents, 30)
        self.assertEqual(r["completion_only"], {"lark": 6, "moss": 1})
        self.assertEqual(r["stopped_state"], {"lark": 6, "moss": 7})
        self.assertEqual((r["winner_c"], r["winner_s"], r["status"]), ("lark", "moss", "WINNER_FLIP"))

    def test_k29_is_a_tie_not_a_flip(self):
        r = G.score_at(self.agents, 29)
        self.assertEqual(r["stopped_state"], {"lark": 6, "moss": 6})
        self.assertEqual(r["status"], "TIE")

    def test_first_flip_in_the_sweep_is_k30(self):
        flips = [k for k in KS_SWEEP if G.score_at(self.agents, k)["status"] == "WINNER_FLIP"]
        self.assertEqual(flips[0], 30)

    def test_declared_table_equal_exits_0(self):
        code, out, err = call("score", fx("plant", "traces.json"), fx("plant", "expected.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("k=30 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=7 winner=moss | WINNER_FLIP", out)
        self.assertTrue(out.endswith("result=MATCH (7 of 7 rows equal the declared table)\n"))

    def test_declared_count_mismatch_exits_1(self):
        code, out, err = call("score", fx("plant", "traces.json"), fx("plant", "expected_wrong_count.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("  MISMATCH k=30: stopped_state not as declared\n", out)
        self.assertTrue(out.endswith("result=MISMATCH (1 of 7 rows differ)\n"))

    def test_declared_tie_as_flip_mismatch_exits_1(self):
        code, out, err = call("score", fx("plant", "traces.json"), fx("plant", "expected_tie_as_flip.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("  MISMATCH k=29: status not as declared\n", out)


class ControlTests(unittest.TestCase):
    def test_control_has_no_flip_at_any_tested_k(self):
        agents = traces("control")
        rows = G.load_expected(fx("control", "expected.json"), agents)
        self.assertEqual([r["k"] for r in rows], [10, 20, 29, 30, 31, 40, 60])
        for k in [r["k"] for r in rows] + list(KS_SWEEP):
            self.assertNotEqual(G.score_at(agents, k)["status"], "WINNER_FLIP", k)

    def test_control_declared_table_exits_0(self):
        code, out, err = call("score", fx("control", "traces.json"), fx("control", "expected.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("WINNER_FLIP", out)


class InvariantTests(unittest.TestCase):
    def test_completion_only_never_above_stopped_state(self):
        for name in ("plant", "control", "boundary"):
            agents = traces(name)
            for k in KS_SWEEP:
                r = G.score_at(agents, k)
                for a in agents:
                    self.assertLessEqual(r["completion_only"][a], r["stopped_state"][a], (name, k, a))

    def test_change_after_submit_is_denied(self):
        for f in ("traces_changed_after_submit.json", "traces_second_submit_passes.json"):
            code, out, err = call("score", fx("violation", f), fx("plant", "expected.json"))
            self.assertEqual((code, out), (2, ""), f)
            self.assertTrue(err.startswith("DENY frozen_violated: "), err)
            self.assertEqual(err.count("\n"), 1)


class ReadOffTests(unittest.TestCase):
    def planted(self):
        return set(readjson(fx("readoff", "planted.json"))["planted"])

    def flagged(self, out):
        return {line.split()[1] for line in out.splitlines() if line.startswith("flag ")}

    def test_flags_exactly_the_planted_tasks(self):
        code, out, err = call("readoff", fx("plant", "traces.json"), fx("readoff", "real_k30.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(self.flagged(out), self.planted())
        self.assertTrue(out.endswith("readoff k=30 tolerance_tasks=0 flagged=3 verdict=READ_OFF_DIVERGES\n"))

    def test_tolerance_is_counted_in_tasks(self):
        code, out, err = call("readoff", fx("plant", "traces.json"), fx("readoff", "real_k30_tolerance3.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.flagged(out), self.planted())
        self.assertTrue(out.endswith("verdict=READ_OFF_WITHIN_TOLERANCE\n"))

    def test_real_equal_to_the_cut_long_trace_flags_nothing(self):
        code, out, err = call("readoff", fx("plant", "traces.json"), fx("readoff", "real_k30_same.json"))
        self.assertEqual((code, out, err), (0, "readoff k=30 tolerance_tasks=0 flagged=0 verdict=READ_OFF_MATCHES\n", ""))


class DenyTests(unittest.TestCase):
    def cases(self):
        root = fx("deny")
        return sorted(os.listdir(root))

    def test_every_deny_fixture(self):
        names = self.cases()
        self.assertEqual(len(names), 36)
        codes = {n.split("__")[0] for n in names}
        self.assertTrue({"missing_input", "bad_json", "unknown_key", "frozen_violated"} <= codes)
        for name in names:
            with self.subTest(name=name):
                d = fx("deny", name)
                argv = readjson(os.path.join(d, "cmd.json"))["argv"]
                code, out, err = call(argv[0], *[os.path.join(d, a) for a in argv[1:]])
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(err.count("\n"), 1)
                self.assertTrue(err.startswith("DENY %s: " % name.split("__")[0]), err)

    def test_usage_without_arguments(self):
        code, out, err = call()
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_input: "))

    def test_step_gap_is_denied_at_load(self):
        with self.assertRaises(G.Deny) as ctx:
            G.load_traces(fx("deny", "bad_step__gap", "traces.json"))
        self.assertEqual(ctx.exception.code, "bad_step")

    def test_invariant_violation_is_a_deny(self):
        bad = {"x": {"t": [{"step": 1, "workspace_passes": True, "submitted": True}]},
               "y": {"t": [{"step": 1, "workspace_passes": True, "submitted": True}]}}
        bad["x"]["t"].append({"step": 2, "workspace_passes": False, "submitted": False})
        with self.assertRaises(G.Deny) as ctx:
            G.score_at(bad, 2)
        self.assertEqual(ctx.exception.code, "invariant_violated")


class MutantRunnerTests(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))

    def test_load_failure_is_a_crash_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_errors_only_is_a_crash(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")

    def test_missing_probe_is_runner_error_never_a_kill_or_crash(self):
        self.assertEqual(mutants.classify(1, '{"failures": 3, "errors": 0}\n', False, "m"), "RUNNER_ERROR")

    def test_failure_with_probe_is_a_kill(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m"), "KILLED")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")


if __name__ == "__main__":
    unittest.main()
