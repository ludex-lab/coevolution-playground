"""Tests for check.py and robustness.py. Every check runs in process (so mutants.py can swap a module), offline."""

import copy
import hashlib
import io
import json
import os
import sys
import time
import unittest
from decimal import Decimal

import check as C
import mutants
import robustness as R

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
TASKS = os.path.join(HERE, "tasks.json")
CARDS = os.path.join(HERE, "cards")
READER = os.path.join(HERE, "reader_outputs.json")
PLANT = ("p-sum-plus-one", "p-sum-ten-pct", "p-bridge-decoy", "p-round-terms", "p-unit-grams",
         "p-product-ten-pct", "p-parts-off-two")
CLEAN = ("c-sum-crates", "c-sum-seed-boundary", "c-product-price", "c-product-salt", "c-bridge-two",
         "c-bridge-three", "c-sum-parts-boundary", "c-sum-fees-extra-cited")
RECALL = ("r-sum-missing", "r-bridge-missing")


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = C.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def pinned():
    return C.load(TASKS, CARDS, READER)


def verdicts(arm, tasks=None, deck=None, outputs=None):
    t, d, o = pinned()
    t = t if tasks is None else tasks
    d = d if deck is None else deck
    o = o if outputs is None else outputs
    return {tid: (v, detail) for tid, v, detail in C.evaluate(t, d, o, arm)}


class PinnedTests(unittest.TestCase):
    """The pinned fixtures are a regression pin: their verdicts are written in expected.json."""

    def test_both_arms_match_the_declared_table(self):
        expected = json.loads(read(os.path.join(HERE, "expected.json")))
        for arm in ("A", "B"):
            got = {tid: v for tid, (v, _) in verdicts(arm).items()}
            self.assertEqual(got, expected[arm])
            code, out, err = call(TASKS, CARDS, READER, "--arm", arm, "--expect", os.path.join(HERE, "expected.json"))
            self.assertEqual((code, err, out.splitlines()[-1]), (0, "", "result=MATCH"))

    def test_one_wrong_declared_verdict_exits_1(self):
        code, out, err = call(TASKS, CARDS, READER, "--expect", os.path.join(FX, "expected_wrong.json"))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("MISMATCH task=p-bridge-decoy declared=OK observed=ESCALATE compose_wrong", out)
        self.assertEqual(out.splitlines()[-1], "result=MISMATCH")

    def test_flagged_tasks_exit_1_and_all_ok_exits_0(self):
        code, out, _ = call(TASKS, CARDS, READER)
        self.assertEqual(code, 1)
        self.assertIn("summary arm=B tasks=18 OK=8 recall_missing=2 compose_wrong=7 unit_mismatch=1", out)
        t, d, o = pinned()
        clean = {k: v for k, v in t.items() if k in CLEAN}
        self.assertTrue(all(v == "OK" for _, v, _ in C.evaluate(clean, d, o, "B")))
        doc = json.loads(read(TASKS))
        doc["tasks"] = [x for x in doc["tasks"] if x["id"] in CLEAN]
        rdoc = json.loads(read(READER))
        rdoc["outputs"] = [x for x in rdoc["outputs"] if x["task"] in CLEAN]
        lines, rc = C.run_loaded(C.parse_tasks(json.dumps(doc).encode()), d,
                                 C.parse_outputs(json.dumps(rdoc).encode(), clean, d), "B", None)
        self.assertEqual(rc, 0)


class PlantTests(unittest.TestCase):
    def test_arm_a_passes_every_plant_and_arm_b_flags_every_plant(self):
        a, b = verdicts("A"), verdicts("B")
        self.assertGreaterEqual(len(PLANT), 4)
        for tid in PLANT:
            self.assertEqual(a[tid][0], "OK", tid)
            self.assertEqual(b[tid][0], "ESCALATE compose_wrong", tid)
        metric = sum(b[t][0] != "OK" for t in PLANT) - sum(a[t][0] != "OK" for t in PLANT)
        self.assertEqual(metric, 7)

    def test_plants_cover_sum_bridge_product_and_rounding_unit(self):
        t, _, _ = pinned()
        self.assertEqual({t[x]["operator"] for x in PLANT}, {"sum", "product", "bridge"})
        self.assertEqual(t["p-round-terms"]["unit"], "kg")
        self.assertEqual(t["p-unit-grams"]["unit"], "kg")

    def test_printed_differences_carry_their_unit(self):
        b = verdicts("B")
        self.assertEqual(b["p-sum-plus-one"][1], "answer=58 expected=57 diff=+1 credits")
        self.assertEqual(b["p-sum-ten-pct"][1], "answer=74 expected=82 diff=-8 credits")
        self.assertEqual(b["p-bridge-decoy"][1], "answer=287 expected=312 diff=-25 credits")
        self.assertEqual(b["p-round-terms"][1], "answer=7.8 expected=7.750 diff=+0.050 kg")
        self.assertEqual(b["p-unit-grams"][1], "answer=2625 expected=2.625 diff=+2622.375 kg")
        self.assertEqual(b["p-product-ten-pct"][1], "answer=151 expected=168 diff=-17 credits")
        self.assertEqual(b["p-parts-off-two"][1], "answer=87 expected=85 diff=+2 parts")


class CleanTests(unittest.TestCase):
    def test_no_false_flags_from_either_arm(self):
        self.assertGreaterEqual(len(CLEAN), 6)
        for arm in ("A", "B"):
            v = verdicts(arm)
            self.assertEqual([t for t in CLEAN if v[t][0] != "OK"], [], arm)

    def test_tolerance_boundary_is_inclusive(self):
        t, d, o = pinned()
        self.assertEqual(o["c-sum-seed-boundary"]["answer"] - C.recompute(t["c-sum-seed-boundary"], d, o["c-sum-seed-boundary"]),
                         Decimal("0.01"))
        self.assertEqual(o["c-sum-parts-boundary"]["answer"] - 85, -1)
        self.assertEqual(verdicts("B")["c-sum-parts-boundary"][0], "OK")

    def test_an_extra_cited_card_is_not_summed(self):
        t, d, o = pinned()
        self.assertIn("crate.east", o["c-sum-fees-extra-cited"]["cited_keys"])
        self.assertEqual(C.recompute(t["c-sum-fees-extra-cited"], d, o["c-sum-fees-extra-cited"]), 55)


class RecallControlTests(unittest.TestCase):
    def test_both_arms_flag_recall_missing(self):
        for arm in ("A", "B"):
            v = verdicts(arm)
            self.assertEqual(v["r-sum-missing"], ("ESCALATE recall_missing", "missing=crate.north"), arm)
            self.assertEqual(v["r-bridge-missing"], ("ESCALATE recall_missing", "missing=hub.delta"), arm)

    def test_arm_b_checks_recall_itself(self):
        t, d, o = pinned()
        self.assertEqual(C.arm_b(t["r-sum-missing"], o["r-sum-missing"], d), ("ESCALATE recall_missing", "missing=crate.north"))

    def test_recall_missing_wins_even_when_the_number_is_right(self):
        t, d, o = pinned()
        cards = {k: d[k] for k in t["r-sum-missing"]["keys"]}
        self.assertEqual(o["r-sum-missing"]["answer"], sum(c["value"] for c in cards.values()))


class UnitTests(unittest.TestCase):
    def test_disagreeing_units_hold(self):
        self.assertEqual(verdicts("B")["h-grain-units"], ("HOLD unit_mismatch", "units=g,kg task_unit=kg"))
        self.assertEqual(verdicts("A")["h-grain-units"][0], "OK")

    def test_product_needs_exactly_one_dimensioned_card(self):
        t, d, o = pinned()
        task = dict(t["c-product-price"], keys=["price.unit", "crate.north"])
        self.assertFalse(C.units_agree(task, [d["price.unit"], d["crate.north"]])[0])
        self.assertTrue(C.units_agree(t["c-product-price"], [d["price.unit"], d["count.crates"]])[0])

    def test_bridge_end_unit_must_match_the_task(self):
        t, d, _ = pinned()
        task = dict(t["c-bridge-two"], unit="kg")
        self.assertFalse(C.units_agree(task, [d["route.beta"], d["depot.south"]])[0])


class SelfReportTests(unittest.TestCase):
    """F3: required keys and operator come only from tasks.json."""

    def test_reader_that_declares_keys_or_operator_is_denied(self):
        for name in ("task_file_mismatch__required_keys", "task_file_mismatch__operator", "task_file_mismatch__tolerance"):
            code, out, err = call(TASKS, CARDS, os.path.join(FX, "deny", name, "reader_outputs.json"))
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err.startswith("DENY task_file_mismatch: "), err)

    def test_editing_tasks_json_changes_the_verdict(self):
        _, d, o = pinned()
        doc = json.loads(read(TASKS))
        for item in doc["tasks"]:
            if item["id"] == "r-sum-missing":
                item["keys"] = ["fee.base", "fee.extra"]
            if item["id"] == "c-product-price":
                item["operator"] = "sum"
        edited = C.parse_tasks(json.dumps(doc).encode())
        b = verdicts("B", tasks=edited)
        self.assertEqual(b["r-sum-missing"], ("ESCALATE compose_wrong", "answer=76 expected=55 diff=+21 credits"))
        self.assertEqual(b["c-product-price"], ("HOLD unit_mismatch", "units=credits,factor task_unit=credits"))
        self.assertEqual(verdicts("A", tasks=edited)["r-sum-missing"][0], "OK")

    def test_reader_keys_or_operator_cannot_change_the_verdict(self):
        before = {arm: verdicts(arm) for arm in ("A", "B")}
        _, _, o = pinned()
        smuggled = copy.deepcopy(o)
        smuggled["r-sum-missing"]["required_keys"] = ["fee.base", "fee.extra"]
        smuggled["r-sum-missing"]["keys"] = ["fee.base", "fee.extra"]
        smuggled["c-product-price"]["operator"] = "sum"
        smuggled["p-bridge-decoy"]["keys"] = ["route.alpha", "hub.delta", "depot.south"]
        for arm in ("A", "B"):
            self.assertEqual(verdicts(arm, outputs=smuggled), before[arm])

    def test_tasks_json_is_pinned_in_sha256sums_and_readme(self):
        digest = hashlib.sha256(read(TASKS, "rb")).hexdigest()
        self.assertIn("%s  tasks.json\n" % digest, read(os.path.join(HERE, "SHA256SUMS")))
        self.assertIn(digest, read(os.path.join(HERE, "README.md")))


class DenyTests(unittest.TestCase):
    def test_every_deny_fixture(self):
        names = sorted(os.listdir(os.path.join(FX, "deny")))
        self.assertEqual(len(names), 34)
        codes = {n.split("__")[0] for n in names}
        self.assertEqual(len(codes), 12)
        self.assertTrue(codes <= set(C.DENY_CODES))
        for name in names:
            with self.subTest(name=name):
                d = os.path.join(FX, "deny", name)
                argv = json.loads(read(os.path.join(d, "cmd.json")))["argv"]
                args, prev = [], ""
                for a in argv:
                    args.append(a if a.startswith("--") or prev == "--arm" else os.path.join(d, a))
                    prev = a
                code, out, err = call(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(err.count("\n"), 1)
                self.assertTrue(err.startswith("DENY %s: " % name.split("__")[0]), err)

    def test_timeout_is_a_deny(self):
        self.assertEqual(C.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})
        t, d, o = pinned()
        with self.assertRaises(C.Deny) as ctx:
            C.evaluate(t, d, o, "B", deadline=time.monotonic() - 1)
        self.assertEqual(ctx.exception.code, "timeout")

    def test_bool_answer_and_duplicate_keys(self):
        self.assertRaises(C.Deny, C.parse_json, b'{"a": 1, "a": 2}', "x")
        with self.assertRaises(C.Deny) as ctx:
            C.number(True, "answer")
        self.assertEqual(ctx.exception.code, "bad_type")


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.recorded = read(os.path.join(HERE, "robustness_output.txt"))

    def test_generator_size_seed_and_mix(self):
        files, meta = R.generate()
        self.assertEqual((R.SEED, R.N, len(meta)), (20261209, 300, 300))
        self.assertGreaterEqual(R.N, 200)
        self.assertEqual({m[1] for m in meta.values()}, {"sum", "product", "bridge"})
        self.assertEqual({m[0] for m in meta.values()}, {"clean", "plus_minus_one", "ten_pct", "wrong_bridge", "recall"})
        self.assertEqual(files, R.generate()[0])

    def test_report_equals_the_recorded_output(self):
        self.assertEqual("".join(line + "\n" for line in R.report()), self.recorded)

    def test_recorded_ratios(self):
        for line in ("| planted compose_wrong flagged (all 142 planted) | 0/142 (0.0%) | 118/142 (83.1%) |",
                     "| planted compose_wrong flagged (118 outside the declared tolerance) | 0/118 (0.0%) | 118/118 (100.0%) |",
                     "| false flags on clean tasks (137) | 0/137 (0.0%) | 0/137 (0.0%) |",
                     "| recall_missing flagged (21) | 21/21 (100.0%) | 21/21 (100.0%) |"):
            self.assertIn(line + "\n", self.recorded)

    def test_recorded_table_is_in_the_readme(self):
        block = self.recorded.split("BEGIN_TABLE\n")[1].split("END_TABLE")[0].rstrip("\n")
        self.assertIn(block, read(os.path.join(HERE, "README.md")))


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

    def test_timeout_setting(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})


class DocTests(unittest.TestCase):
    def test_readme_scope_and_why_new(self):
        text = read(os.path.join(HERE, "README.md"))
        for phrase in ("in this toy, with these fixtures", "regression pin", "#170", "#177", "#179", "Why new",
                       "2612.13022", "CC BY 4.0", "no claim about any model"):
            self.assertIn(phrase, text)

    def test_readme_counts_the_tests(self):
        n = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]).countTestCases()
        self.assertIn("unittest suite (%d tests)" % n, read(os.path.join(HERE, "README.md")))

    def test_day_readme_rows_and_footer(self):
        text = read(os.path.join(HERE, "..", "README.md"))
        footer = "Do not merge experiment PRs without Ork review."
        self.assertEqual(text.count(footer), 1)
        self.assertTrue(text.endswith(footer + "\n") and not text.endswith("\n\n"))
        rows = [line for line in text.splitlines() if line.startswith("- ")]
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].startswith("- [w48-role-split-explore-floor]("))
        self.assertTrue(rows[1].startswith("- [w48-recall-is-not-composition]("))
        self.assertIn("in this toy, with these fixtures", rows[1])
        self.assertFalse(any(line.startswith(("<<<<<<<", "=======", ">>>>>>>")) for line in text.splitlines()))


if __name__ == "__main__":
    unittest.main()
