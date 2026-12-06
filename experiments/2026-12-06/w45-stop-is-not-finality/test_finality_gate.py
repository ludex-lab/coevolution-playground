"""unittest suite for the handoff finality gate. Run: python3 -B -m unittest"""

import io
import json
import os
import unittest

import finality_gate
import mutants
import oracle

G = finality_gate
HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
CASES = os.path.join(HERE, "cases.json")
DECLARED = os.path.join(HERE, "declared.json")
T = {"seconds": 300, "on_expiry": "DENY"}
PLAIN = {"stop_retires_queued": False, "completion_retires_callbacks": False,
         "completion_retires_copybacks": False, "barrier_retires_all": False}

# Authored verdicts copied from the PACK plant table (arm A, arm B), not from declared.json.
AUTHORED = {
    "q1": ("PASS", "FAIL false_finality"), "q2": ("PASS", "FAIL false_finality"),
    "q3": ("PASS", "FAIL false_finality"), "q4": ("PASS", "FAIL false_finality"),
    "q5": ("PASS", "PASS retired"), "q6": ("PASS", "PASS retired"),
    "q7": ("PASS", "ESCALATE guarantee_unknown"), "q8": ("FAIL", "PASS retired"),
    "q9": ("FAIL", "FAIL false_finality"), "q10": ("PASS", "PASS retired"),
}


def gate(cases_path, declared_path, clock=None):
    out, err = io.StringIO(), io.StringIO()
    if clock is None:
        rc = G.run([cases_path, declared_path], out, err)
    else:
        rc = G.run([cases_path, declared_path], out, err, clock=clock)
    return rc, out.getvalue(), err.getvalue()


def gate_docs(cases_doc, declared_doc):
    """Run the gate on in-memory documents through load_json_bytes."""
    try:
        cases = G.load_cases(G.load_json_bytes(json.dumps(cases_doc).encode("utf-8"), "cases file"))
        declared = G.load_declared(G.load_json_bytes(json.dumps(declared_doc).encode("utf-8"), "declared file"))
    except G.Deny as exc:
        return ("DENY", exc.code, exc.detail)
    return ("OK", G.observe(cases), declared)


def one_case(events, provider=None):
    return {"TIMEOUT": dict(T), "providers": {"p": dict(PLAIN if provider is None else provider)},
            "cases": [{"id": "c1", "provider": "p", "events": events}]}


def ev(*names):
    out = []
    for name in names:
        if "(" in name:
            kind, arg = name[:-1].split("(")
            out.append((kind, arg))
        else:
            out.append((name, None))
    return out


ROW = {"TIMEOUT": dict(T), "rows": [["c1", "PASS", "signalled", "PASS", "retired", "-"]]}


class Plants(unittest.TestCase):
    def setUp(self):
        self.cases = G.load_cases(G.read_file(CASES, "cases file"))

    def test_gate_exit_zero_on_plants(self):
        rc, out, err = gate(CASES, DECLARED)
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.endswith("table equals declared.json (10 rows)\n"))

    def test_plants_match_authored_verdicts(self):
        rows = G.observe(self.cases)
        self.assertEqual([r[0] for r in rows], list(AUTHORED))
        for row in rows:
            self.assertEqual((row[1], row[3] + " " + row[4]), AUTHORED[row[0]], row[0])

    def test_plant_ops_lists(self):
        ops = {r[0]: r[5] for r in G.observe(self.cases)}
        self.assertEqual(ops["q1"], "op1,op2")
        self.assertEqual(ops["q2"], "op2")
        self.assertEqual(ops["q3"], "op1")
        self.assertEqual(ops["q4"], "op1")
        self.assertEqual(ops["q7"], "op1,op2")
        self.assertEqual(ops["q9"], "op1,op2")
        self.assertEqual(ops["q10"], "-")

    def test_oracle_agrees_on_plants(self):
        for cid, provider, events in self.cases:
            self.assertEqual(oracle.oracle_verdict(events, provider), G.arm_b(events, provider), cid)

    def test_edges_fixture(self):
        d = os.path.join(FIX, "valid", "edges")
        rc, out, err = gate(os.path.join(d, "cases.json"), os.path.join(d, "declared.json"))
        self.assertEqual((rc, err), (0, ""))
        for cid, provider, events in G.load_cases(G.read_file(os.path.join(d, "cases.json"), "c")):
            self.assertEqual(oracle.oracle_verdict(events, provider), G.arm_b(events, provider), cid)


class ArmRules(unittest.TestCase):
    def test_arm_a_signal_only(self):
        self.assertEqual(G.arm_a(ev("submit(op1)", "stop_requested", "handoff(o2)"), PLAIN), ("PASS", "signalled"))
        self.assertEqual(G.arm_a(ev("submit(op1)", "handoff(o2)", "complete(op1)"), PLAIN), ("FAIL", "no_signal"))

    def test_stop_retires_only_when_declared_true(self):
        events = ev("submit(op1)", "stop_requested", "handoff(o2)")
        self.assertEqual(G.arm_b(events, dict(PLAIN, stop_retires_queued=True))[0], "PASS")
        self.assertEqual(G.arm_b(events, PLAIN)[0], "FAIL")
        self.assertEqual(G.arm_b(events, {})[0], "ESCALATE")

    def test_stop_before_submit_does_not_retire(self):
        events = ev("stop_requested", "submit(op1)", "handoff(o2)")
        self.assertEqual(G.arm_b(events, dict(PLAIN, stop_retires_queued=True)), ("FAIL", "false_finality", "op1"))

    def test_completion_guarantee_retires_callback(self):
        events = ev("submit(op1)", "complete(op1)", "callback_queued(op1)", "handoff(o2)")
        self.assertEqual(G.arm_b(events, dict(PLAIN, completion_retires_callbacks=True))[0], "PASS")
        events = ev("submit(op1)", "complete(op1)", "copyback_deferred(op1)", "handoff(o2)")
        self.assertEqual(G.arm_b(events, dict(PLAIN, completion_retires_copybacks=True))[0], "PASS")

    def test_barrier_needs_declared_true(self):
        events = ev("submit(op1)", "barrier", "handoff(o2)")
        self.assertEqual(G.arm_b(events, PLAIN)[0], "FAIL")
        self.assertEqual(G.arm_b(events, {})[0], "ESCALATE")

    def test_fail_dominates_escalate(self):
        events = ev("submit(op1)", "submit(op2)", "stop_requested", "submit(op3)", "handoff(o2)")
        self.assertEqual(G.arm_b(events, {}), ("FAIL", "false_finality", "op3"))

    def test_events_after_handoff_do_not_rescue(self):
        events = ev("submit(op1)", "handoff(o2)", "complete(op1)")
        self.assertEqual(G.arm_b(events, PLAIN), ("FAIL", "false_finality", "op1"))

    def test_no_owned_ops_is_retired(self):
        self.assertEqual(G.arm_b(ev("handoff(o2)", "submit(op9)"), PLAIN), ("PASS", "retired", "-"))

    def test_small_sweep_agrees(self):
        for events in oracle.sweep_sequences():
            if len(events) > 4:
                continue
            for provider in oracle.provider_tables():
                self.assertEqual(oracle.oracle_verdict(list(events), provider), G.arm_b(list(events), provider))

    def test_sweep_size_is_fixed(self):
        self.assertEqual(len(oracle.ALPHABET), 15)
        self.assertEqual(len(oracle.sweep_sequences()), 30727)
        self.assertEqual(len(oracle.provider_tables()), 81)


class Fixtures(unittest.TestCase):
    def test_deny_fixtures(self):
        names = sorted(os.listdir(os.path.join(FIX, "deny")))
        self.assertEqual(len(names), 28)
        for name in names:
            d = os.path.join(FIX, "deny", name)
            c = os.path.join(d, "cases.json")
            rc, out, err = gate(c if os.path.exists(c) else CASES, os.path.join(d, "declared.json"))
            code, variant = name.split("__")
            self.assertEqual((rc, out), (2, ""), name)
            self.assertEqual(err.count("\n"), 1, name)
            self.assertTrue(err.startswith("DENY %s: " % code), name + " " + err)
            if code == "bad_input":
                tag = err.split(": ")[1]
                want = "guarantee_not_bool" if variant.startswith("guarantee_") else variant
                self.assertTrue(want.startswith(tag), name + " " + err)

    def test_mismatch_fixtures(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), 8)
        for name in names:
            rc, out, err = gate(CASES, os.path.join(FIX, "mismatch", name, "declared.json"))
            self.assertEqual((rc, err), (1, ""), name)
            self.assertIn("MISMATCH row", out, name)

    def test_same_counts_still_mismatch(self):
        rc, out, _ = gate(CASES, os.path.join(FIX, "mismatch", "verdicts_swapped_same_counts", "declared.json"))
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("MISMATCH row"), 2)


class StrictInput(unittest.TestCase):
    def test_string_true_refused(self):
        r = gate_docs(one_case(["submit(op1)", "handoff(o2)"], dict(PLAIN, stop_retires_queued="true")), ROW)
        self.assertEqual(r[:2], ("DENY", "bad_input"))
        self.assertTrue(r[2].startswith("guarantee_not_bool"))

    def test_int_one_refused(self):
        r = gate_docs(one_case(["submit(op1)", "handoff(o2)"], dict(PLAIN, barrier_retires_all=1)), ROW)
        self.assertEqual(r[:2], ("DENY", "bad_input"))
        self.assertTrue(r[2].startswith("guarantee_not_bool"))

    def test_on_expiry_must_be_deny(self):
        for value in ("PASS", "ESCALATE", "HOLD", "SAFE_FALLBACK", "deny"):
            doc = one_case(["submit(op1)", "complete(op1)", "handoff(o2)"])
            doc["TIMEOUT"] = {"seconds": 300, "on_expiry": value}
            self.assertEqual(gate_docs(doc, ROW)[:2], ("DENY", "bad_timeout"), value)
            self.assertEqual(gate_docs(one_case(["handoff(o2)"]),
                                       {"TIMEOUT": {"seconds": 300, "on_expiry": value}, "rows": []})[:2],
                             ("DENY", "bad_timeout"), value)

    def test_timeout_constant(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(G.ON_EXPIRY_ACCEPTED, ("DENY",))

    def test_runtime_timeout_is_deny(self):
        ticks = iter([0.0, 301.0])
        rc, out, err = gate(CASES, DECLARED, clock=lambda: next(ticks))
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY timeout: "))
        self.assertEqual(err.count("\n"), 1)

    def test_valid_one_case(self):
        r = gate_docs(one_case(["submit(op1)", "complete(op1)", "handoff(o2)"]), ROW)
        self.assertEqual(r[0], "OK")
        self.assertEqual(G.compare(r[1], r[2]), [])

    def test_wrong_argc(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(G.run([CASES], out, err), 2)
        self.assertTrue(err.getvalue().startswith("DENY missing_input: "))


class Runner(unittest.TestCase):
    def test_required_list(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(mutants.REQUIRED), 15)
        self.assertIn("probe_unchecked", mutants.REQUIRED)
        for name in mutants.REQUIRED:
            self.assertIn(name, names)

    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")

    def test_load_failure_is_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")

    def test_missing_probe_is_not_a_kill(self):
        stdout = json.dumps({"failures": 3, "errors": 0}) + "\n"
        self.assertEqual(mutants.classify(0, stdout, False, "m"), "RUNNER_ERROR")

    def test_probe_and_failure_is_a_kill(self):
        stdout = "PROBE_LOADED m\n" + json.dumps({"failures": 1, "errors": 0}) + "\n"
        self.assertEqual(mutants.classify(1, stdout, False, "m"), "KILLED")
        stdout = "PROBE_LOADED m\n" + json.dumps({"failures": 0, "errors": 0}) + "\n"
        self.assertEqual(mutants.classify(0, stdout, False, "m"), "SURVIVED")
        stdout = "PROBE_LOADED m\n" + json.dumps({"failures": 0, "errors": 2}) + "\n"
        self.assertEqual(mutants.classify(1, stdout, False, "m"), "CRASH")


if __name__ == "__main__":
    unittest.main()
