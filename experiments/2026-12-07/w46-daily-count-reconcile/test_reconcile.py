"""Tests for reconcile.py (arm B) and arm_a.py (arm A). Offline, stdlib only; nothing is written in this folder."""

import io
import json
import os
import socket
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import reconcile as G  # noqa: E402
import arm_a as A  # noqa: E402
import mutants  # noqa: E402

FX = os.path.join(HERE, "fixtures")


def issue_path(case):
    return os.path.join(FX, "valid", case + ".json")


def declared_path(name):
    return os.path.join(FX, "declared", name + ".json")


def run_b(case, decl):
    out, err = io.StringIO(), io.StringIO()
    rc = G.main([issue_path(case), declared_path(decl)], out, err)
    return rc, out.getvalue(), err.getvalue()


def run_a(case):
    out, err = io.StringIO(), io.StringIO()
    rc = A.main([issue_path(case)], out, err)
    return rc, out.getvalue(), err.getvalue()


def deny_dir(name, which="both"):
    d = os.path.join(FX, "deny", name)
    return [os.path.join(d, "issue.json"), os.path.join(d, "declared.json")]


def mk_issue(counts, headings, records=None):
    rows = [{"area": "Area %d" % i, "count": c, "record": (records or {}).get(i, "Sample record")}
            for i, c in enumerate(counts)]
    return {"issue": 1, "rows": rows, "blocks": [{"heading": h} for h in headings]}


def mk_declared(notes="undeclared", phrases=("also counted in",), prefixes=("Editor's note", "Correction")):
    return {"crosslist_phrases": list(phrases), "note_prefixes": list(prefixes), "notes_counted": notes}


def result(issue, declared):
    return G.measure(issue, declared)


class ConstantTests(unittest.TestCase):
    def test_timeout_is_exact_and_deny(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})
        self.assertEqual(mutants.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})

    def test_on_unmeasured_is_hold(self):
        self.assertEqual(G.ON_UNMEASURED, "HOLD")


class MeasureTests(unittest.TestCase):
    def test_clean(self):
        m = result(mk_issue([2, 1, 0], ["a", "b", "c"]), mk_declared())
        self.assertEqual((m["table"], m["cross"], m["stories"], m["notes"], m["difference"]), (3, 0, 3, 0, 0))
        self.assertEqual((m["verdict"], m["exit"]), (G.RECONCILED, 0))

    def test_crosslist_subtracts_the_row_count(self):
        m = result(mk_issue([2, 2, 2], ["a", "b", "c", "d"], {1: "Two items; both also counted in Area 0"}), mk_declared())
        self.assertEqual((m["table"], m["cross"], m["difference"]), (6, 2, 0))
        m1 = result(mk_issue([3, 1, 0], ["a", "b", "c"], {1: "x also counted in y"}), mk_declared())
        self.assertEqual((m1["table"], m1["cross"], m1["difference"]), (4, 1, 0))

    def test_crosslist_needs_a_declared_phrase(self):
        m = result(mk_issue([3, 1, 0], ["a", "b", "c"], {1: "x also counted in y"}), mk_declared(phrases=()))
        self.assertEqual((m["difference"], m["verdict"]), (-1, G.ESCALATE))

    def test_notes_are_not_stories(self):
        m = result(mk_issue([1], ["s1", "Editor's note - changed"]), mk_declared(False))
        self.assertEqual((m["stories"], m["notes"], m["difference"], m["verdict"]), (1, 1, 0, G.RECONCILED))

    def test_notes_counted_true_adds_notes(self):
        m = result(mk_issue([2], ["s1", "Correction: x"]), mk_declared(True))
        self.assertEqual((m["stories"], m["notes"], m["difference"], m["verdict"]), (1, 1, 0, G.RECONCILED))
        m = result(mk_issue([1], ["s1", "Correction: x"]), mk_declared(True))
        self.assertEqual((m["difference"], m["verdict"]), (1, G.ESCALATE))

    def test_hold_only_when_convention_is_undeclared(self):
        iss = mk_issue([2], ["s1", "Correction: x"])
        self.assertEqual(result(iss, mk_declared("undeclared"))["verdict"], G.HOLD)
        self.assertEqual(result(iss, mk_declared(False))["verdict"], G.ESCALATE)
        self.assertEqual(result(iss, mk_declared(True))["verdict"], G.RECONCILED)

    def test_hold_covers_plus_and_minus_the_note_count(self):
        minus = result(mk_issue([2], ["s1", "Correction: x"]), mk_declared())
        plus = result(mk_issue([1], ["s1", "s2", "Correction: x"]), mk_declared())
        self.assertEqual((minus["difference"], minus["verdict"]), (-1, G.HOLD))
        self.assertEqual((plus["difference"], plus["verdict"]), (1, G.HOLD))

    def test_hold_needs_a_note_and_an_exact_match(self):
        self.assertEqual(result(mk_issue([2], ["s1"]), mk_declared())["verdict"], G.ESCALATE)
        self.assertEqual(result(mk_issue([3], ["s1", "Correction: x"]), mk_declared())["verdict"], G.ESCALATE)

    def test_escalate_exits_one_and_is_never_a_fix(self):
        m = result(mk_issue([4], ["a", "b", "c"]), mk_declared())
        self.assertEqual((m["verdict"], m["exit"], m["difference"]), (G.ESCALATE, 1, -1))

    def test_null_count_is_not_measured(self):
        m = result(mk_issue([None, 1], ["a", "b"]), mk_declared())
        self.assertEqual((m["verdict"], m["exit"], m["table"], m["difference"]), (G.SAFE_FALLBACK, 0, None, None))

    def test_no_table_is_not_measured(self):
        m = result(mk_issue([], ["a", "b"]), mk_declared())
        self.assertEqual((m["verdict"], m["exit"]), (G.SAFE_FALLBACK, 0))

    def test_empty_issue_with_zeros_reconciles(self):
        m = result(mk_issue([0, 0, 0], []), mk_declared())
        self.assertEqual((m["verdict"], m["table"], m["stories"]), (G.RECONCILED, 0, 0))

    def test_zero_table_with_a_story_escalates(self):
        self.assertEqual(result(mk_issue([0, 0], ["a"]), mk_declared())["verdict"], G.ESCALATE)

    def test_difference_sign_is_printed_minus_table(self):
        self.assertEqual(result(mk_issue([2], ["a", "b", "c"]), mk_declared())["difference"], 1)
        self.assertEqual(result(mk_issue([4], ["a", "b", "c"]), mk_declared())["difference"], -1)


class NotePrefixTests(unittest.TestCase):
    P = ["Editor's note", "Correction"]

    def test_ascii_apostrophe_matches(self):
        self.assertTrue(G.is_note("Editor's note - changed", self.P))

    def test_entity_form_matches_once_decoded(self):
        self.assertTrue(G.is_note("Editor&#x27;s note - changed", self.P))
        self.assertTrue(G.is_note("Editor&#39;s note - changed", self.P))

    def test_typographic_apostrophe_alone_does_not_match(self):
        self.assertFalse(G.is_note("Editor\u2019s note - changed", self.P))
        self.assertFalse(G.is_note("Editor&#x2019;s note - changed", self.P))

    def test_typographic_apostrophe_changes_the_verdict_on_the_observed_shape(self):
        ascii_issue = mk_issue([2, 1], ["a", "b", "c", "Editor's note - changed"])
        typo_issue = mk_issue([2, 1], ["a", "b", "c", "Editor\u2019s note - changed"])
        self.assertEqual(result(ascii_issue, mk_declared(False))["verdict"], G.RECONCILED)
        self.assertEqual(result(typo_issue, mk_declared(False))["verdict"], G.ESCALATE)

    def test_prefix_must_start_the_heading(self):
        self.assertFalse(G.is_note("Sample update; Correction rules explained", self.P))
        self.assertFalse(G.is_note("Notebook tool cuts drafting time", self.P))
        self.assertTrue(G.is_note("Correction: withdrawn item", self.P))

    def test_declared_prefix_must_be_ascii(self):
        with self.assertRaises(G.Deny) as ctx:
            G.check_phrases(["Editor\u2019s note"], "note_prefixes", True)
        self.assertEqual(ctx.exception.code, "bad_value")


class AuthoredTableTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(FX, "authored.json"), encoding="utf-8") as fh:
            self.runs = json.load(fh)["runs"]

    def test_nineteen_runs(self):
        self.assertEqual(len(self.runs), 19)

    def test_arm_b_matches_every_authored_verdict_and_exit(self):
        for r in self.runs:
            with self.subTest(run=r["run"]):
                rc, out, err = run_b(r["issue"], r["declared"])
                self.assertEqual(err, "")
                self.assertIn("verdict=" + r["arm_b"], out)
                self.assertEqual(rc, r["exit"])

    def test_arm_a_matches_every_authored_result(self):
        for r in self.runs:
            with self.subTest(run=r["run"]):
                rc, out, err = run_a(r["issue"])
                self.assertIn("arm_a=" + r["arm_a"], out)
                self.assertEqual(rc, 0 if r["arm_a"] == "OK" else 1)

    def test_arm_a_false_alarms_on_cross_list_and_uncounted_note(self):
        for case, decl in (("v02_crosslisted", "d_undeclared"), ("v03_crosslisted_two", "d_undeclared"),
                           ("v04_uncounted_note", "d_false"), ("v11_entity_apostrophe", "d_false")):
            with self.subTest(case=case):
                self.assertEqual(run_a(case)[0], 1)
                self.assertEqual(run_b(case, decl)[0], 0)
                self.assertIn("verdict=RECONCILED", run_b(case, decl)[1])

    def test_arm_a_passes_where_arm_b_holds(self):
        self.assertEqual(run_a("v05_counted_correction")[0], 0)
        self.assertIn("verdict=HOLD", run_b("v05_counted_correction", "d_undeclared")[1])

    def test_the_three_notes_conventions_on_one_issue(self):
        got = [run_b("v05_counted_correction", d)[1].split("verdict=")[1].strip()
               for d in ("d_undeclared", "d_true", "d_false")]
        self.assertEqual(got, [G.HOLD, G.RECONCILED, G.ESCALATE])

    def test_safe_fallback_line_is_printed_and_never_says_reconciled(self):
        rc, out, err = run_b("v06_text_only", "d_undeclared")
        self.assertEqual(rc, 0)
        self.assertIn("verdict=SAFE_FALLBACK not_measured", out)
        self.assertIn("on_unmeasured=HOLD", out)
        self.assertNotIn("RECONCILED", out)
        self.assertIn("table=n/a", out)

    def test_output_is_one_line_with_unit_story(self):
        rc, out, err = run_b("v10_no_table", "d_undeclared")
        self.assertEqual(out.count("\n"), 1)
        rc, out, err = run_b("v07_missing_story", "d_undeclared")
        self.assertEqual(out, "issue=9007 table=4 cross_listed=0 stories=3 notes=0 difference=-1 story "
                              "verdict=ESCALATE unexplained_difference\n")

    def test_deterministic(self):
        self.assertEqual(run_b("v05_counted_correction", "d_undeclared"), run_b("v05_counted_correction", "d_undeclared"))

    def test_no_network(self):
        def boom(*a, **k):
            raise AssertionError("network used")
        with mock.patch.object(socket, "socket", boom):
            self.assertEqual(run_b("v01_clean", "d_undeclared")[0], 0)


class DenyTests(unittest.TestCase):
    def test_every_deny_fixture(self):
        names = sorted(os.listdir(os.path.join(FX, "deny")))
        self.assertGreaterEqual(len(names), 8)
        self.assertEqual(len(names), 36)
        codes = set()
        for name in names:
            with self.subTest(name=name):
                out, err = io.StringIO(), io.StringIO()
                rc = G.main(deny_dir(name), out, err)
                self.assertEqual(rc, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertRegex(err.getvalue(), r"^DENY [a-z_]+: [^\n]+\n$")
                code = err.getvalue().split(":")[0].split(" ")[1]
                self.assertEqual(code, name.split("__")[0])
                codes.add(code)
        for needed in ("unknown_key", "bad_count", "duplicate_area", "missing_key", "bad_json", "bad_bytes",
                       "oversized", "bad_notes_counted", "bad_timeout", "bad_on_unmeasured", "missing_input"):
            self.assertIn(needed, codes)

    def test_count_shapes_are_denied(self):
        for variant in ("negative", "string_three", "true", "float"):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(G.main(deny_dir("bad_count__" + variant), out, err), 2)
            self.assertTrue(err.getvalue().startswith("DENY bad_count: "))

    def test_arm_a_shares_the_strict_loader(self):
        out, err = io.StringIO(), io.StringIO()
        rc = A.main([deny_dir("bad_count__true")[0]], out, err)
        self.assertEqual((rc, out.getvalue()), (2, ""))
        self.assertTrue(err.getvalue().startswith("DENY bad_count: "))

    def test_wrong_argument_count(self):
        for argv in ([], ["one"], ["a", "b", "c"]):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(G.main(argv, out, err), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().startswith("DENY missing_input: "))
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(A.main([], out, err), 2)

    def test_on_expiry_deny_is_the_only_value(self):
        for name in ("bad_timeout__expiry", "bad_timeout__seconds", "bad_timeout__extra_field"):
            err = io.StringIO()
            self.assertEqual(G.main(deny_dir(name), io.StringIO(), err), 2)
            self.assertTrue(err.getvalue().startswith("DENY bad_timeout: "))

    def test_timeout_denies(self):
        with self.assertRaises(G.Deny) as ctx:
            G.on_alarm(0, None)
        self.assertEqual(ctx.exception.code, "timeout")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(G, "measure", side_effect=G.Deny("timeout", "ran long")):
            rc = G.main([issue_path("v01_clean"), declared_path("d_undeclared")], out, err)
        self.assertEqual((rc, out.getvalue(), err.getvalue()), (2, "", "DENY timeout: ran long\n"))

    def test_detail_is_one_line(self):
        self.assertEqual(G.Deny("c", "a\nb  c").detail, "a b c")


class FixtureTests(unittest.TestCase):
    def test_valid_fixtures_are_plain_ascii_json(self):
        for kind in ("valid", "declared"):
            for name in os.listdir(os.path.join(FX, kind)):
                with open(os.path.join(FX, kind, name), "rb") as fh:
                    raw = fh.read()
                self.assertTrue(raw.isascii(), name)
                json.loads(raw.decode("ascii"))

    def test_fixture_readme_has_the_synthetic_label(self):
        with open(os.path.join(FX, "README.md"), encoding="utf-8") as fh:
            self.assertIn("SYNTHETIC", fh.read())

    def test_fourteen_issues_and_four_declared(self):
        self.assertEqual(len(os.listdir(os.path.join(FX, "valid"))), 14)
        self.assertEqual(len(os.listdir(os.path.join(FX, "declared"))), 4)


class MutantRunnerTests(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        v = mutants.classify(None, "", True, "m")
        self.assertEqual(v, "TIMEOUT")
        self.assertFalse(mutants.is_killed(v))

    def test_load_failure_is_a_crash_not_a_kill(self):
        v = mutants.classify(mutants.LOAD_FAILED, "", False, "m")
        self.assertEqual(v, "CRASH")
        self.assertFalse(mutants.is_killed(v))

    def test_missing_probe_is_runner_error_never_a_kill_or_crash(self):
        for rc, out in ((0, "no probe\n"), (0, ""), (1, '{"failures": 3, "errors": 0}\n'), (0, None),
                        (0, "PROBE_LOADED other\n" + '{"failures": 1, "errors": 0}\n')):
            v = mutants.classify(rc, out, False, "m")
            self.assertEqual(v, "RUNNER_ERROR", (rc, out))
            self.assertFalse(mutants.is_killed(v))

    def test_bad_result_line_is_runner_error(self):
        self.assertEqual(mutants.classify(0, "PROBE_LOADED m\nnot json\n", False, "m"), "RUNNER_ERROR")

    def test_errors_only_is_a_crash(self):
        v = mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m")
        self.assertEqual(v, "CRASH")
        self.assertFalse(mutants.is_killed(v))

    def test_kill_and_survive(self):
        self.assertTrue(mutants.is_killed(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m")))
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")

    def test_tally(self):
        c = mutants.tally(["KILLED", "CRASH", "TIMEOUT", "SURVIVED", "RUNNER_ERROR", "KILLED"])
        self.assertEqual(c, {"KILLED": 2, "CRASH": 1, "TIMEOUT": 1, "SURVIVED": 1, "RUNNER_ERROR": 1})

    def test_required_mutants_present(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for r in mutants.REQUIRED:
            self.assertIn(r, names)
        self.assertGreaterEqual(len(mutants.REQUIRED), 5)


if __name__ == "__main__":
    unittest.main()
