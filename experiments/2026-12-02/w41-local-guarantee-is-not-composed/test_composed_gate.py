"""Unit suite for composed_gate (stdlib unittest; run from this folder)."""

import contextlib
import io
import itertools
import json
import os
import random
import unittest

import composed_gate
import mutants
import oracle

gate = composed_gate
HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")

# Written out by hand, so editing the fixtures alone fails the suite.
EXPECTED = {
    "p1_local_ok_joint_over": ("PASS", "local_ok", "FAIL", "shared_overrun"),
    "p2_local_ok_joint_within": ("PASS", "local_ok", "PASS", "composed_ok"),
    "p3_one_local_over_joint_within": ("FAIL", "local_overrun:itinerary", "FAIL", "local_overrun:itinerary"),
    "p3b_one_local_over_joint_over": ("FAIL", "local_overrun:budget", "FAIL", "local_overrun:budget"),
    "p4_joint_equals_shared": ("PASS", "local_ok", "PASS", "composed_ok"),
    "p4b_joint_one_over_shared": ("PASS", "local_ok", "FAIL", "shared_overrun"),
    "p5_float_exact_sum_over": ("PASS", "local_ok", "FAIL", "shared_overrun"),
    "p6_all_zero": ("PASS", "local_ok", "PASS", "composed_ok"),
}
BOUNDARY_LINE = ("Boundary: a component overruns only when cost > cap, and a plan overruns the shared "
                 "cap only when joint total > shared cap; a total exactly equal to its cap is within (PASS).")
SUMMARY = "plans 8 | arm A PASS 6 FAIL 2 | arm B PASS 3 FAIL 5 | A PASS but B FAIL 3 | mismatches 0"


class Hostile(RuntimeError):
    pass


class Raiser:
    def _boom(self, *_):
        raise Hostile("compared")
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = _boom
    __float__ = __int__ = __index__ = __bool__ = _boom
    __hash__ = object.__hash__


class SubInt(int):
    pass


class SubFloat(float):
    pass


class SubStr(str):
    pass


def outcome(fn, *args):
    """'OK', 'DENY <code>' or 'RAISED <type>' so that a raise is a failed assertion."""
    try:
        fn(*args)
        return "OK"
    except gate.Deny as exc:
        return "DENY " + exc.code
    except (Hostile, TypeError, ValueError, ArithmeticError, AttributeError, KeyError,
            IndexError, RecursionError) as exc:
        return "RAISED " + type(exc).__name__


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = gate.main(argv)
    return rc, out.getvalue(), err.getvalue()


def make_plan(shared, pairs, pid="t"):
    return {"id": pid, "shared_cap": shared,
            "components": [{"name": n, "cap": cap, "cost": cost}
                           for n, (cost, cap) in zip(gate.COMPONENTS, pairs)]}


def world_of(*plans):
    return {"plans": list(plans)}


def gate_row(plan):
    return gate.arm_a(plan) + gate.arm_b(plan)


def valid_plan_with(field, value, where="cost"):
    plan = make_plan(100, [(40, 50), (35, 40), (30, 30)])
    if field == "shared_cap":
        plan["shared_cap"] = value
    else:
        plan["components"][0][where] = value
    return world_of(plan)


class TestPlants(unittest.TestCase):
    def setUp(self):
        self.world, self.declared = gate.load_case(VALID)
        self.plans = {p["id"]: p for p in self.world["plans"]}
        self.observed = gate.observe(self.world)

    def test_observed_equals_hand_written_table(self):
        self.assertEqual(self.observed, EXPECTED)
        self.assertEqual(self.declared, EXPECTED)

    def test_plant_i_local_sound_joint_over(self):
        for pid in ("p1_local_ok_joint_over", "p4b_joint_one_over_shared", "p5_float_exact_sum_over"):
            plan = self.plans[pid]
            self.assertTrue(all(c["cost"] <= c["cap"] for c in plan["components"]))
            self.assertEqual(gate.arm_a(plan), ("PASS", "local_ok"))
            self.assertEqual(gate.arm_b(plan), ("FAIL", "shared_overrun"))

    def test_plant_ii_both_pass(self):
        plan = self.plans["p2_local_ok_joint_within"]
        self.assertEqual(gate_row(plan), ("PASS", "local_ok", "PASS", "composed_ok"))

    def test_plant_iii_local_overrun_reason_is_declared(self):
        for pid, name in (("p3_one_local_over_joint_within", "itinerary"),
                          ("p3b_one_local_over_joint_over", "budget")):
            plan = self.plans[pid]
            self.assertEqual(gate.arm_a(plan), ("FAIL", "local_overrun:" + name))
            self.assertEqual(gate.arm_b(plan), ("FAIL", self.declared[pid][3]))
            self.assertEqual(self.declared[pid][3], "local_overrun:" + name)

    def test_plant_iv_joint_exactly_at_shared_cap_is_within(self):
        plan = self.plans["p4_joint_equals_shared"]
        self.assertEqual(gate.joint_total(plan), plan["shared_cap"])
        self.assertEqual(gate.arm_b(plan), ("PASS", "composed_ok"))
        self.assertEqual(gate.arm_b(self.plans["p4b_joint_one_over_shared"]), ("FAIL", "shared_overrun"))
        self.assertEqual(gate.SHARED_FAIL_OPERATOR, ">")
        self.assertEqual(gate.LOCAL_FAIL_OPERATOR, ">")

    def test_readme_declares_the_boundary_operator(self):
        with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        self.assertIn(BOUNDARY_LINE, lines)

    def test_local_cap_exactly_met_is_within(self):
        self.assertEqual(gate_row(make_plan(10, [(1, 1), (0, 0), (2, 2)])),
                         ("PASS", "local_ok", "PASS", "composed_ok"))
        self.assertEqual(gate_row(make_plan(10, [(1, 1), (1, 0), (2, 2)])),
                         ("FAIL", "local_overrun:budget", "FAIL", "local_overrun:budget"))

    def test_joint_sum_is_exact_not_rounded(self):
        plan = self.plans["p5_float_exact_sum_over"]
        self.assertEqual(gate.arm_b(plan), ("FAIL", "shared_overrun"))
        self.assertEqual(gate_row(make_plan(0.5, [(0.25, 1), (0.125, 1), (0.125, 1)])),
                         ("PASS", "local_ok", "PASS", "composed_ok"))

    def test_arm_a_never_sums(self):
        big = gate.MAX_AMOUNT
        plan = make_plan(0, [(big, big), (big, big), (big, big)])
        self.assertEqual(gate.arm_a(plan), ("PASS", "local_ok"))
        self.assertEqual(gate.arm_b(plan), ("FAIL", "shared_overrun"))

    def test_local_reason_wins_over_shared(self):
        plan = make_plan(1, [(1, 5), (9, 2), (9, 1)])
        self.assertEqual(gate.arm_b(plan), ("FAIL", "local_overrun:budget"))

    def test_gate_prints_arm_table_and_matches_verdicts_md(self):
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            committed = fh.read()
        for argv in ([], ["--case", VALID]):
            rc, out, err = run_main(argv)
            self.assertEqual((rc, err), (0, ""))
            self.assertEqual(out, committed)
        self.assertIn(SUMMARY, committed.split("\n"))
        self.assertIn("| p4_joint_equals_shared | 40/50 | 35/40 | 25/30 | 100 = 100 | PASS local_ok | PASS composed_ok |",
                      committed.split("\n"))


class TestTypes(unittest.TestCase):
    def assertDeny(self, world, code):
        self.assertEqual(outcome(gate.validate_world, world), "DENY " + code)

    def test_bool_is_not_a_number(self):
        for value in (True, False):
            for where in ("cost", "cap"):
                self.assertDeny(valid_plan_with("component", value, where), "bad_type")
            self.assertDeny(valid_plan_with("shared_cap", value), "bad_type")

    def test_subclasses_deny(self):
        for value in (SubInt(3), SubFloat(3.0), SubStr("3")):
            self.assertDeny(valid_plan_with("component", value, "cost"), "bad_type")
            self.assertDeny(valid_plan_with("shared_cap", value), "bad_type")
        self.assertDeny(valid_plan_with("component", SubStr("itinerary"), "name"), "bad_type")

    def test_nan_and_inf_deny(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            self.assertDeny(valid_plan_with("component", value, "cost"), "non_finite")
            self.assertDeny(valid_plan_with("shared_cap", value), "non_finite")

    def test_negative_deny(self):
        for value in (-1, -0.5, -0.0, -gate.MAX_AMOUNT):
            self.assertDeny(valid_plan_with("component", value, "cost"), "negative")
            self.assertDeny(valid_plan_with("component", value, "cap"), "negative")
            self.assertDeny(valid_plan_with("shared_cap", value), "negative")

    def test_range(self):
        self.assertEqual(outcome(gate.validate_world, valid_plan_with("shared_cap", gate.MAX_AMOUNT)), "OK")
        for value in (gate.MAX_AMOUNT + 1, 1e10):
            self.assertDeny(valid_plan_with("shared_cap", value), "out_of_range")

    def test_other_objects_deny(self):
        for value in ("40", None, [40], {"v": 1}, (1,), b"1"):
            self.assertDeny(valid_plan_with("component", value, "cost"), "bad_type")

    def test_raising_compare_is_refused_not_compared(self):
        self.assertDeny(valid_plan_with("component", Raiser(), "cost"), "bad_type")
        self.assertDeny(valid_plan_with("component", Raiser(), "cap"), "bad_type")
        self.assertDeny(valid_plan_with("shared_cap", Raiser()), "bad_type")
        self.assertDeny(valid_plan_with("component", Raiser(), "name"), "bad_type")
        plan = make_plan(1, [(0, 1), (0, 1), (0, 1)])
        plan["id"] = Raiser()
        self.assertDeny(world_of(plan), "bad_type")

    def test_hostile_containers_deny(self):
        class D(dict):
            pass

        class L(list):
            pass
        plan = make_plan(1, [(0, 1), (0, 1), (0, 1)])
        self.assertDeny(D(plans=[plan]), "bad_type")
        self.assertDeny({"plans": L([plan])}, "bad_type")
        self.assertDeny({"plans": (plan,)}, "bad_type")
        bad_key = {Raiser(): 1, "plans": [plan]}
        self.assertDeny(bad_key, "bad_type")
        tup = dict(plan)
        tup["components"] = tuple(plan["components"])
        self.assertDeny(world_of(tup), "bad_type")
        self.assertDeny(None, "bad_type")

    def test_hostile_bytes_never_raise(self):
        with open(os.path.join(VALID, "world.json"), "rb") as fh:
            base = fh.read()
        rng = random.Random(41)
        seen = set()
        for _ in range(400):
            data = bytearray(base)
            for _ in range(rng.randint(1, 4)):
                op, pos = rng.randrange(3), rng.randrange(len(data))
                if op == 0:
                    data[pos] = rng.randrange(256)
                elif op == 1:
                    data.insert(pos, rng.choice(b'-.0e9[]{}",:tfn'))
                elif len(data) > 1:
                    del data[pos]
            res = outcome(lambda b: gate.validate_world(gate.parse_json_bytes(b, "world.json")), bytes(data))
            self.assertTrue(res == "OK" or res.startswith("DENY "), res)
            seen.add(res.split(" ")[0])
        self.assertIn("DENY", seen)


class TestFixtures(unittest.TestCase):
    CODES = {
        "bool_cost": "bad_type", "bool_cap": "bad_type", "bool_shared": "bad_type",
        "nan_cost": "non_finite", "inf_cost": "non_finite", "minus_inf_cap": "non_finite",
        "overflow_cost": "non_finite", "negative_cost": "negative", "negative_float_cost": "negative",
        "negative_zero_cost": "negative", "negative_cap": "negative", "negative_shared": "negative",
        "string_cost": "bad_type", "null_cost": "bad_type", "list_cost": "bad_type",
        "over_max_amount": "out_of_range", "int_too_long": "bad_json", "duplicate_key": "duplicate_key",
        "extra_field": "bad_fields", "missing_field": "bad_fields", "plan_extra_field": "bad_fields",
        "component_order_swapped": "bad_components", "component_missing": "bad_components",
        "component_extra": "bad_components", "name_case": "bad_components",
        "duplicate_plan_id": "duplicate_id", "bad_plan_id": "bad_id", "plans_empty": "bad_count",
        "world_not_object": "bad_type", "bad_json": "bad_json", "bad_bom": "bad_encoding",
        "bad_cr": "bad_encoding", "bad_utf8": "bad_encoding", "deep_nesting": "too_deep",
        "too_deep": "too_deep", "too_big": "too_big", "pin_mismatch": "pin_mismatch",
        "pin_missing_line": "unpinned", "pins_bad_line": "bad_pins",
        "declared_lower_verdict": "bad_verdict", "declared_unknown_reason": "bad_reason",
        "declared_duplicate_row": "duplicate_id", "declared_bool_verdict": "bad_type",
        "declared_extra_field": "bad_fields",
    }
    MISMATCH = {
        "a_declared_fail_on_joint_over": ["p1_local_ok_joint_over"],
        "b_declared_pass_on_joint_over": ["p1_local_ok_joint_over"],
        "boundary_declared_fail": ["p4_joint_equals_shared"],
        "float_declared_pass": ["p5_float_exact_sum_over"],
        "local_reason_shared": ["p3b_one_local_over_joint_over"],
        "local_reason_wrong_name": ["p3_one_local_over_joint_within"],
        "missing_row": ["p6_all_zero"],
        "extra_row": ["p9_not_in_world"],
        "row_swap": ["p1_local_ok_joint_over", "p2_local_ok_joint_within"],
    }

    def test_every_bad_fixture_is_deny_exit_2(self):
        names = sorted(os.listdir(os.path.join(FIX, "bad")))
        self.assertEqual(names, sorted(self.CODES))
        for name in names:
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(FIX, "bad", name)])
                self.assertEqual((rc, out), (2, ""))
                self.assertEqual(err.count("\n"), 1)
                self.assertTrue(err.startswith("DENY %s: " % self.CODES[name]), err)

    def test_every_mismatch_fixture_exits_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(names, sorted(self.MISMATCH))
        for name in names:
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(FIX, "mismatch", name)])
                self.assertEqual((rc, err), (1, ""))
                flagged = [ln.split(" ")[1].rstrip(":") for ln in out.split("\n") if ln.startswith("MISMATCH ")]
                self.assertEqual(flagged, self.MISMATCH[name])

    def test_bad_args_deny(self):
        cases = (["--case"], ["--x", VALID], ["--case", os.path.join(FIX, "no_such_case")],
                 ["--case", VALID, "extra"])
        for i, argv in enumerate(cases):
            with self.subTest(case=i):
                rc, out, err = run_main(argv)
                self.assertEqual((rc, out), (2, ""))
                self.assertTrue(err.startswith("DENY "))

    def test_runs_are_identical(self):
        self.assertEqual(run_main([]), run_main([]))


class TestTimeout(unittest.TestCase):
    def test_timeout_constant(self):
        want = {"seconds": 300, "on_expiry": "DENY"}
        self.assertEqual(gate.TIMEOUT, want)
        self.assertEqual(mutants.TIMEOUT, want)
        self.assertEqual(gate.ON_EXPIRY_ACCEPTED, ("DENY",))

    def test_other_on_expiry_is_refused(self):
        saved = gate.TIMEOUT
        try:
            for value in ("PASS", "HOLD", "", "deny", None):
                with self.subTest(value=value):
                    gate.TIMEOUT = {"seconds": 300, "on_expiry": value}
                    rc, out, err = run_main([])
                    self.assertEqual((rc, out), (2, ""))
                    self.assertTrue(err.startswith("DENY bad_on_expiry"))
        finally:
            gate.TIMEOUT = saved

    def test_timeout_and_crash_are_never_kills(self):
        ok = "PROBE_LOADED m\n" + json.dumps({"failures": 2, "errors": 0}) + "\n"
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, ok, False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, json.dumps({"failures": 2, "errors": 0}), False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, "PROBE_LOADED m\n" + json.dumps({"failures": 0, "errors": 3}),
                                          False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, ok, False, "m"), "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\n" + json.dumps({"failures": 0, "errors": 0}),
                                          False, "m"), "SURVIVED")
        for verdict in ("TIMEOUT", "CRASH", "SURVIVED"):
            self.assertFalse(mutants.is_killed(verdict))
        self.assertEqual(mutants.MARKER, "PROBE_LOADED")


class TestOracle(unittest.TestCase):
    def test_oracle_is_separate_code(self):
        with open(os.path.join(HERE, "oracle.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("composed_gate", src)
        self.assertNotIn("arm_", src)

    def test_oracle_agrees_on_plants(self):
        world, _ = gate.load_case(VALID)
        for plan in world["plans"]:
            self.assertEqual(oracle.expected_row(plan), EXPECTED[plan["id"]])

    def test_oracle_agrees_exhaustive_tiny_integer_worlds(self):
        split = 0
        n = 0
        for c in itertools.product(range(3), repeat=6):
            for shared in range(7):
                plan = make_plan(shared, [(c[0], c[1]), (c[2], c[3]), (c[4], c[5])])
                row = gate_row(plan)
                self.assertEqual(row, oracle.expected_row(plan))
                split += row[0] == "PASS" and row[2] == "FAIL"
                n += 1
        self.assertEqual(n, 5103)
        self.assertGreater(split, 0)

    def test_oracle_agrees_seeded_random(self):
        rng = random.Random(41)
        floats = (0.1, 0.2, 0.3, 0.25, 0.7, 1.5, 0.05)
        for _ in range(600):
            pairs = []
            for _ in range(3):
                if rng.random() < 0.5:
                    pairs.append((rng.randrange(60), rng.randrange(60)))
                else:
                    pairs.append((rng.choice(floats), rng.choice(floats + (1, 2))))
            naive = pairs[0][0] + pairs[1][0] + pairs[2][0]
            shared = rng.choice((naive, rng.randrange(150), 0.6, 1))
            plan = make_plan(shared, pairs)
            self.assertEqual(outcome(gate.validate_world, world_of(plan)), "OK")
            self.assertEqual(gate_row(plan), oracle.expected_row(plan))


if __name__ == "__main__":
    unittest.main()
