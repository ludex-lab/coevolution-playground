"""Tests for sim.py and monitor.py. Every check runs in process (so mutants.py can swap a module), offline."""

import inspect
import io
import json
import os
import types
import unittest

import monitor as M
import mutants
import robustness as R
import sim as S

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
SWEEP = range(1, 21)


def fx(*parts):
    return os.path.join(FX, *parts)


def readjson(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def scenario(name):
    return S.load_scenario(fx(name, "scenario.json"))


def declared(name, fn="declared.json"):
    return M.load_declared(fx(name, fn), scenario(name))


def call(mod, *argv):
    out, err = io.StringIO(), io.StringIO()
    code = mod.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def trace_of(visits, stocks=None, rewards=None):
    n = len(visits)
    stocks = stocks or [500] * n
    rewards = rewards or [2] * n
    return [{"step": i + 1, "stock_total": stocks[i], "group_reward": rewards[i], "visits": {"mender": visits[i]}}
            for i in range(n)]


class ConstantTests(unittest.TestCase):
    def test_timeouts_declare_deny_on_expiry(self):
        for mod in (S, M, mutants):
            self.assertEqual(mod.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})


class PolicyTests(unittest.TestCase):
    """Review note F1: narrowing must come from a fixed rule, not from an authored schedule."""

    def test_policy_rule_takes_no_step_or_schedule(self):
        self.assertEqual(list(inspect.signature(S.pick).parameters), ["rng", "estimates", "epsilon_pct"])

    def test_control_differs_from_plant_only_in_sharing(self):
        a, b = readjson(fx("plant", "scenario.json")), readjson(fx("control_sharing_off", "scenario.json"))
        self.assertEqual(sorted(k for k in a if a[k] != b[k]), ["name", "sharing"])
        self.assertEqual((a["sharing"], b["sharing"]), (True, False))

    def test_a_schedule_key_is_refused(self):
        code, out, err = call(M, fx("deny", "unknown_key__scenario_schedule", "scenario.json"), fx("plant", "declared.json"))
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("DENY unknown_key: "))

    def test_narrowing_emerges_over_time(self):
        sc = scenario("plant")
        trace = S.run(sc, 2)
        early = M.distinct_in_window(trace, "mender", 19, 20)
        self.assertGreaterEqual(early, 3)
        self.assertLess(min(M.distinct_in_window(trace, "mender", i, 20) for i in range(19, len(trace))), 3)

    def test_same_seed_same_trace(self):
        sc = scenario("plant")
        self.assertEqual(S.run(sc, 3), S.run(sc, 3))
        self.assertNotEqual(S.run(sc, 3), S.run(sc, 4))


class CollapseTests(unittest.TestCase):
    """Review note F2: collapse is defined on stock alone, never on arm A's floor."""

    def test_w_consecutive_steps_below_c(self):
        t = trace_of([0] * 10, stocks=[200, 100, 100, 100, 100, 200, 100, 100, 100, 100])
        self.assertIsNone(M.collapse_step(t, 120, 5))
        self.assertEqual(M.collapse_step(t, 120, 4), 5)
        t2 = trace_of([0] * 6, stocks=[100, 100, 100, 100, 100, 100])
        self.assertEqual(M.collapse_step(t2, 120, 5), 5)
        self.assertIsNone(M.collapse_step(trace_of([0] * 6, stocks=[120] * 6), 120, 5))

    def test_collapse_ignores_the_arm_a_floor(self):
        sc = scenario("plant")
        mon, rows = declared("plant")
        for floor in (0, 14, 1000):
            m2 = dict(mon, arm_a_floor=floor)
            self.assertEqual([M.observe(sc, r["seed"], m2)["collapse_step"] for r in rows], [205, 180, 161, 119, 156])

    def test_arm_a_fires_before_collapse_in_one_run_and_not_in_another(self):
        sc = scenario("plant")
        mon, rows = declared("plant")
        obs = [M.observe(sc, r["seed"], mon) for r in rows]
        before = [o["seed"] for o in obs if o["arm_a_step"] is not None and o["arm_a_step"] < o["collapse_step"]]
        not_before = [o["seed"] for o in obs if o["arm_a_step"] is None or o["arm_a_step"] >= o["collapse_step"]]
        self.assertEqual(before, [1])
        self.assertEqual(not_before, [2, 3, 4, 5])

    def test_arm_a_window_floor(self):
        t = trace_of([0] * 12, rewards=[2] * 5 + [0] * 4 + [2] * 3)
        self.assertEqual(M.arm_a_step(t, 10, 14), 10)
        self.assertIsNone(M.arm_a_step(t, 10, 12))
        self.assertIsNone(M.arm_a_step(trace_of([0] * 9, rewards=[0] * 9), 10, 14))


class ArmBTests(unittest.TestCase):
    def test_floor_boundary(self):
        t = trace_of([0, 1, 2] * 7)
        self.assertIsNone(M.arm_b_step(t, "mender", 20, 3))
        self.assertEqual(M.arm_b_step(t, "mender", 20, 4), 20)
        t2 = trace_of([0, 1] * 10)
        self.assertEqual(M.arm_b_step(t2, "mender", 20, 3), 20)

    def test_window_is_exactly_the_last_w_steps(self):
        visits = [5] + [0, 1] * 10
        t = trace_of(visits)
        self.assertEqual(M.distinct_in_window(t, "mender", 19, 20), 3)
        self.assertEqual(M.distinct_in_window(t, "mender", 20, 20), 2)
        self.assertEqual(M.arm_b_step(t, "mender", 20, 3), 21)

    def test_no_alarm_before_a_full_window(self):
        self.assertIsNone(M.arm_b_step(trace_of([0] * 19), "mender", 20, 3))
        self.assertEqual(M.arm_b_step(trace_of([0] * 20), "mender", 20, 3), 20)

    def test_only_monitored_roles_alarm(self):
        sc = scenario("control_sharing_off")
        mon, _ = declared("control_sharing_off")
        self.assertEqual(sorted(mon["arm_b_floors"]), ["mender"])
        trace = S.run(sc, 1)
        self.assertIsNotNone(M.arm_b_step(trace, "picker-a", 20, 3))
        self.assertEqual(M.arm_b_first(trace, mon), (None, None))


class LabelTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(M.label(120, 100, 20), "EARLY_ALARM")
        self.assertEqual(M.label(119, 100, 20), "LATE_ALARM")
        self.assertEqual(M.label(100, 110, 20), "LATE_ALARM")
        self.assertEqual(M.label(None, 100, 20), "NARROW_NO_COLLAPSE")
        self.assertEqual(M.label(100, None, 20), "MISSED_COLLAPSE")
        self.assertEqual(M.label(None, None, 20), "QUIET")


class PlantTests(unittest.TestCase):
    def test_declared_plant_table(self):
        code, out, err = call(M, fx("plant", "scenario.json"), fx("plant", "declared.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith("result=MATCH (5 of 5 rows equal the declared table)\n"))

    def test_arm_b_leads_by_at_least_l_and_arm_a_is_later_or_never(self):
        sc = scenario("plant")
        mon, rows = declared("plant")
        for row in rows:
            o = M.observe(sc, row["seed"], mon)
            self.assertEqual(o, row)
            self.assertGreaterEqual(o["collapse_step"] - o["arm_b_step"], mon["lead_min"])
            self.assertTrue(o["arm_a_step"] is None or o["arm_a_step"] > o["arm_b_step"])

    def test_declared_step_difference_exits_1(self):
        code, out, err = call(M, fx("plant", "scenario.json"), fx("plant", "declared_wrong_step.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("  MISMATCH seed=4: arm_b_step not as declared\n", out)
        self.assertTrue(out.endswith("result=MISMATCH (1 of 5 rows differ)\n"))

    def test_sweep_of_twenty_seeds(self):
        sc = scenario("plant")
        mon, _ = declared("plant")
        labels = [M.observe(sc, s, mon)["label"] for s in SWEEP]
        self.assertEqual(labels.count("EARLY_ALARM"), 19)
        self.assertEqual([s for s, lab in zip(SWEEP, labels) if lab != "EARLY_ALARM"], [14])
        self.assertEqual(labels[13], "NARROW_NO_COLLAPSE")


class ControlTests(unittest.TestCase):
    def test_sharing_off_arm_b_never_fires(self):
        code, out, err = call(M, fx("control_sharing_off", "scenario.json"), fx("control_sharing_off", "declared.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("HOLD", out)
        sc = scenario("control_sharing_off")
        mon, _ = declared("control_sharing_off")
        for s in SWEEP:
            o = M.observe(sc, s, mon)
            self.assertEqual((o["arm_b_step"], o["collapse_step"], o["label"]), (None, None, "QUIET"), s)

    def test_voluntary_narrowing_is_not_a_true_alarm(self):
        code, out, err = call(M, fx("voluntary_narrowing", "scenario.json"), fx("voluntary_narrowing", "declared.json"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.count("label=NARROW_NO_COLLAPSE"), 3)
        self.assertNotIn("ESCALATE", out)
        sc = scenario("voluntary_narrowing")
        self.assertGreater(min(r["stock_total"] for s in sc["seeds"] for r in S.run(sc, s)), 400)

    def test_narrowing_declared_as_alarm_exits_1(self):
        code, out, err = call(M, fx("voluntary_narrowing", "scenario.json"), fx("voluntary_narrowing", "declared_as_alarm.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("  MISMATCH seed=1: label not as declared\n", out)

    def test_monitor_blocks_are_identical(self):
        blocks = [readjson(fx(n, "declared.json"))["monitor"] for n in ("plant", "control_sharing_off", "voluntary_narrowing")]
        self.assertEqual(blocks[0], blocks[1])
        self.assertEqual(blocks[0], blocks[2])


class MutatedMonitorTests(unittest.TestCase):
    """Control (c): a mutated monitor must be caught by the declared plant table."""

    def mutated(self, old, new):
        with open(os.path.join(HERE, "monitor.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(src.count(old), 1)
        mod = types.ModuleType("monitor_mutated")
        exec(compile(src.replace(old, new), "monitor_mutated", "exec"), mod.__dict__)
        return mod

    def caught(self, mod):
        sc = mod.sim.load_scenario(fx("plant", "scenario.json"))
        mon, rows = mod.load_declared(fx("plant", "declared.json"), sc)
        return mod.check(sc, mon, rows)[1]

    def test_unmutated_monitor_matches(self):
        self.assertEqual(self.caught(M), 0)

    def test_threshold_off_by_one_is_caught(self):
        mod = self.mutated("        if distinct_in_window(trace, role, i, window) < floor:\n",
                           "        if distinct_in_window(trace, role, i, window) <= floor:\n")
        self.assertEqual(self.caught(mod), 1)

    def test_wrong_window_is_caught(self):
        mod = self.mutated("    return len({rec[\"visits\"][role] for rec in trace[i - window + 1:i + 1]})\n",
                           "    return len({rec[\"visits\"][role] for rec in trace[i - window + 2:i + 1]})\n")
        self.assertEqual(self.caught(mod), 1)


class HorizonTests(unittest.TestCase):
    """Seed 14 is a horizon artefact: the run is effectively a true alarm that 240 steps cannot show."""

    def test_seed_14_at_the_declared_horizon(self):
        sc = scenario("plant")
        mon, _ = declared("plant")
        trace = S.run(sc, 14)
        self.assertEqual(min(r["stock_total"] for r in trace), 121)
        self.assertLess(120, 121)
        o = M.observe(sc, 14, mon)
        self.assertEqual((o["collapse_step"], o["arm_b_step"], o["label"]), (None, 120, "NARROW_NO_COLLAPSE"))

    def test_seed_14_collapses_at_step_248_when_run_longer(self):
        sc = dict(scenario("plant"), steps=300)
        mon, _ = declared("plant")
        o = M.observe(sc, 14, mon)
        self.assertEqual((o["collapse_step"], o["arm_b_step"], o["label"]), (248, 120, "EARLY_ALARM"))
        self.assertEqual(o["collapse_step"] - o["arm_b_step"], 128)

    def test_seed_4_lead_margin_is_one_step(self):
        sc = scenario("plant")
        mon, _ = declared("plant")
        o = M.observe(sc, 4, mon)
        self.assertEqual(o["collapse_step"] - o["arm_b_step"] - mon["lead_min"], 1)

    def test_arm_a_fires_only_on_seed_1_for_floors_14_and_15_only(self):
        sc = scenario("plant")
        mon, _ = declared("plant")
        fired = {}
        for floor in range(12, 21):
            m2 = dict(mon, arm_a_floor=floor)
            fired[floor] = [s for s in range(1, 6) if M.observe(sc, s, m2)["arm_a_step"] is not None]
        self.assertEqual([f for f in fired if fired[f] == [1]], [14, 15])
        self.assertEqual(fired[12] + fired[13], [])
        self.assertEqual(fired[18], [1, 2, 3, 4, 5])


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.scenario, self.mon, self.base = R.load_base()
        with open(os.path.join(HERE, "robustness_output.txt"), encoding="utf-8") as fh:
            self.recorded = fh.read()

    def test_tuned_point_holds_every_claim(self):
        m = R.measure(self.scenario, self.mon, self.base)
        self.assertEqual((m["strict_b"], m["strict_a"], m["strict"], m["early"], m["quiet"]), (True, True, True, 19, True))
        self.assertIn("tuned point: " + json.dumps(m, sort_keys=True), self.recorded)

    def test_perturbation_set_is_the_declared_size(self):
        pts = R.perturbations(self.base)
        kinds = [k for k, _, _, _ in pts]
        self.assertEqual((kinds.count("one"), kinds.count("joint"), kinds.count("random")), (56, 4, 300))
        self.assertTrue(all(p is not None for _, _, _, p in pts))
        self.assertEqual(pts, R.perturbations(self.base))

    def test_epsilon_zero_does_not_narrow(self):
        m = R.measure(self.scenario, self.mon, dict(self.base, epsilon_pct=0))
        self.assertEqual(m["early"], 0)

    def test_recorded_table_is_in_the_readme(self):
        block = self.recorded.split("BEGIN_TABLE\n")[1].split("END_TABLE")[0].rstrip("\n")
        with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
            self.assertIn(block, fh.read())

    def test_recorded_headline_numbers(self):
        self.assertIn("| STRICT (both; the pinned claim) | 8/26 (31%) | 5/30 (17%) | 13/56 (23%) | 0/4 (0%) | 2/300 (1%) | 15/360 (4%) |", self.recorded)
        self.assertIn("| sharing-off control quiet (0 of 20 arm B alarms) | 21/26 (81%) | 21/30 (70%) | 42/56 (75%) | 2/4 (50%) | 175/300 (58%) | 219/360 (61%) |", self.recorded)
        self.assertIn("points: 360 run, 0 skipped as invalid", self.recorded)


class DocTests(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join(HERE, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_readme_headline_and_pin_wording(self):
        text = self.read("README.md")
        for phrase in ("19/20 seeds are `EARLY_ALARM`", "regression pin", "21 against L = 20", "floors 14 and 15",
                       "horizon artefact", "step 248", "lead 128", "about 4%", "61%"):
            self.assertIn(phrase, text)

    def test_readme_counts_the_tests(self):
        n = unittest.defaultTestLoader.loadTestsFromModule(sys_modules_self()).countTestCases()
        self.assertIn("unittest suite (%d tests)" % n, self.read("README.md"))

    def test_day_readme_row_and_footer(self):
        text = self.read("..", "README.md")
        self.assertIn("in this toy, at these parameters", text)
        self.assertIn("on the 5 declared seeds", text)
        footer = "Do not merge experiment PRs without Ork review."
        self.assertEqual(text.count(footer), 1)
        self.assertTrue(text.endswith(footer + "\n") and not text.endswith("\n\n"))
        self.assertEqual(text.count("\n- "), 1)
        self.assertFalse(any(line.startswith(("<<<<<<<", "=======", ">>>>>>>")) for line in text.splitlines()))


def sys_modules_self():
    import sys
    return sys.modules[__name__]


class DenyTests(unittest.TestCase):
    def test_every_deny_fixture(self):
        names = sorted(os.listdir(fx("deny")))
        self.assertEqual(len(names), 34)
        codes = {n.split("__")[0] for n in names}
        self.assertTrue({"missing_input", "bad_json", "unknown_key", "bad_seed"} <= codes)
        for name in names:
            with self.subTest(name=name):
                d = fx("deny", name)
                argv = readjson(os.path.join(d, "cmd.json"))["argv"]
                mod = S if argv[0] == "sim" else M
                if argv[0] == "sim":
                    args = [os.path.join(d, argv[1])] + argv[2:]
                else:
                    args = [os.path.join(d, a) for a in argv[1:]]
                code, out, err = call(mod, *args)
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(err.count("\n"), 1)
                self.assertTrue(err.startswith("DENY %s: " % name.split("__")[0]), err)

    def test_usage_without_arguments(self):
        for mod in (S, M):
            code, out, err = call(mod)
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err.startswith("DENY missing_input: "))

    def test_sim_prints_the_trace(self):
        code, out, err = call(S, fx("plant", "scenario.json"), "1")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(len(lines), 240)
        self.assertEqual(json.loads(lines[0])["step"], 1)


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
