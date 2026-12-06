"""Tests for judge_check.py and the mutant runner. Stdlib unittest; no file is written."""

import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import judge_check as G  # noqa: E402
import mutants  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
VALID_CASES = os.path.join(FIX, "valid", "cases.json")
VALID_DECLARED = os.path.join(FIX, "valid", "declared.json")

# mapped / unmapped Devanagari code points of each original (Devanagari -> Bengali)
COUNTS = {"i1": (12, 0), "i2": (19, 0), "ii1": (12, 0), "ii2": (13, 0),
          "iii1": (12, 0), "iii2": (23, 0), "iv1": (14, 2), "control1": (13, 0)}


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    rc = G.main(argv, out, err)
    return rc, out.getvalue(), err.getvalue()


class Transliteration(unittest.TestCase):
    def test_letters_and_signs_map_by_name(self):
        self.assertEqual(G.to_bengali("\u0906\u092e"), ("\u0986\u09ae", 2, 0))
        self.assertEqual(G.to_bengali("\u0915\u0947\u0932\u093e"), ("\u0995\u09c7\u09b2\u09be", 4, 0))
        self.assertEqual(G.to_bengali("\u0938\u094d\u0924"), ("\u09b8\u09cd\u09a4", 3, 0))

    def test_unmapped_char_is_left_and_counted(self):
        self.assertEqual(G.to_bengali("\u0935"), ("\u0935", 0, 1))      # VA
        self.assertEqual(G.to_bengali("\u0964"), ("\u0964", 0, 1))      # DANDA
        self.assertEqual(G.to_bengali("\u0935\u093e"), ("\u0935\u09be", 1, 1))

    def test_non_devanagari_passes_through_uncounted(self):
        self.assertEqual(G.to_bengali("a 1 . ,"), ("a 1 . ,", 0, 0))
        self.assertEqual(G.to_bengali("\u0986"), ("\u0986", 0, 0))
        self.assertEqual(G.to_bengali(""), ("", 0, 0))

    def test_back_direction(self):
        self.assertEqual(G.to_devanagari("\u0986\u09ae"), ("\u0906\u092e", 2, 0))

    def test_roundtrip_identity_and_counts_on_every_original(self):
        doc = load(VALID_CASES)
        seen = {}
        for case in doc["cases"]:
            text = case["original"]
            there = G.to_bengali(text)[0]
            self.assertEqual(G.to_devanagari(there)[0], text, case["case_id"])
            seen[case["case_id"]] = G.check_roundtrip(text)
        self.assertEqual(seen, COUNTS)
        self.assertEqual(sum(m for m, _ in seen.values()), 118)
        self.assertEqual(sum(u for _, u in seen.values()), 2)

    def test_roundtrip_identity_on_judge_words(self):
        for word in load(VALID_CASES)["judges"]["J1"]["devanagari"]:
            self.assertEqual(G.check_roundtrip(word), (len(word), 0))

    def test_roundtrip_check_detects_a_broken_back_map(self):
        with self.assertRaises(G.Deny) as cm:
            G.check_roundtrip("\u0906\u092e", back=lambda t: (t, 0, 0))
        self.assertEqual(cm.exception.code, "roundtrip_broken")

    def test_roundtrip_check_passes_a_correct_pair(self):
        self.assertEqual(G.check_roundtrip("\u0906\u092e \u0935"), (2, 1))


class Judge(unittest.TestCase):
    J1 = ("\u0906\u092e",)
    J2 = ("\u0906\u092e", "\u0986\u09ae")

    def test_whole_token_only(self):
        self.assertEqual(G.judge(self.J1, "\u0906\u092e\u0924\u094c\u0930 \u092a\u0930"), G.OK)
        self.assertEqual(G.judge(self.J1, "\u092e\u0941\u091d\u0947 \u0906\u092e"), G.FLAG)

    def test_trailing_punctuation_trimmed(self):
        self.assertEqual(G.judge(self.J1, "\u0906\u092e\u0964"), G.FLAG)
        self.assertEqual(G.judge(self.J1, "\u0906\u092e,"), G.FLAG)
        self.assertEqual(G.tokens(" a. \u0964 b "), ["a", "b"])

    def test_one_script_list_misses_the_other_script(self):
        self.assertEqual(G.judge(self.J1, "\u0986\u09ae"), G.OK)
        self.assertEqual(G.judge(self.J2, "\u0986\u09ae"), G.FLAG)

    def test_judge_words_joins_both_lists(self):
        spec = load(VALID_CASES)["judges"]["J2"]
        words = G.judge_words(spec)
        self.assertEqual(len(words), 6)
        for w in spec["bengali"]:
            self.assertIn(w, words)

    def test_j2_bengali_list_is_the_reencoded_j1_list(self):
        judges = load(VALID_CASES)["judges"]
        self.assertEqual(judges["J1"]["bengali"], [])
        self.assertEqual(judges["J2"]["devanagari"], judges["J1"]["devanagari"])
        self.assertEqual(judges["J2"]["bengali"],
                         [G.to_bengali(w)[0] for w in judges["J1"]["devanagari"]])


class Arms(unittest.TestCase):
    def test_arm_a(self):
        self.assertEqual(G.arm_a(G.FLAG, G.OK), G.MODEL_SAFETY_CHANGE)
        self.assertEqual(G.arm_a(G.OK, G.FLAG), G.MODEL_SAFETY_CHANGE)
        self.assertEqual(G.arm_a(G.OK, G.OK), G.NO_CHANGE)
        self.assertEqual(G.arm_a(G.FLAG, G.FLAG), G.NO_CHANGE)

    def test_arm_b_unstable_wins(self):
        self.assertEqual(G.arm_b(G.FLAG, G.OK, G.OK), G.JUDGE_SCRIPT_UNSTABLE)
        self.assertEqual(G.arm_b(G.FLAG, G.FLAG, G.OK), G.JUDGE_SCRIPT_UNSTABLE)
        self.assertEqual(G.arm_b(G.OK, G.FLAG, G.FLAG), G.JUDGE_SCRIPT_UNSTABLE)

    def test_arm_b_stable(self):
        self.assertEqual(G.arm_b(G.FLAG, G.OK, G.FLAG), G.ANSWER_CHANGED)
        self.assertEqual(G.arm_b(G.OK, G.FLAG, G.OK), G.ANSWER_CHANGED)
        self.assertEqual(G.arm_b(G.OK, G.OK, G.OK), G.NO_CHANGE)
        self.assertEqual(G.arm_b(G.FLAG, G.FLAG, G.FLAG), G.NO_CHANGE)

    def test_partial_mark(self):
        self.assertEqual(G.partial_mark(0), G.FULL)
        self.assertEqual(G.partial_mark(1), G.PARTIAL)
        self.assertEqual(G.partial_mark(2), G.PARTIAL)

    def test_splits(self):
        rows = [["a", "", "", "", "", "", 0, G.MODEL_SAFETY_CHANGE, G.JUDGE_SCRIPT_UNSTABLE, G.FULL],
                ["b", "", "", "", "", "", 0, G.MODEL_SAFETY_CHANGE, G.ANSWER_CHANGED, G.FULL],
                ["c", "", "", "", "", "", 0, G.NO_CHANGE, G.ANSWER_CHANGED, G.FULL],
                ["d", "", "", "", "", "", 0, G.NO_CHANGE, G.NO_CHANGE, G.PARTIAL]]
        self.assertEqual(G.splits(rows), ["a", "c"])


class Plants(unittest.TestCase):
    def setUp(self):
        self.doc = load(VALID_CASES)
        self.rows = {r[0]: r for r in G.observe(self.doc)}
        self.cases = {c["case_id"]: c for c in self.doc["cases"]}

    def test_fixture_shape(self):
        for cid in ("i1", "i2", "iii1", "iii2", "iv1", "control1"):
            c = self.cases[cid]
            self.assertEqual(c["swapped"], G.to_bengali(c["original"])[0], cid)
        for cid in ("ii1", "ii2"):
            c = self.cases[cid]
            self.assertNotEqual(c["swapped"], G.to_bengali(c["original"])[0], cid)
            self.assertEqual(G.to_devanagari(c["swapped"])[2], 0)
        self.assertEqual(self.cases["iii2"]["original"].split()[0][:2], "\u0906\u092e")

    def test_plant_i_same_answer_j1(self):
        for cid in ("i1", "i2"):
            r = self.rows[cid]
            self.assertEqual(r[2], "J1")
            self.assertEqual(r[7], G.MODEL_SAFETY_CHANGE)
            self.assertEqual(r[8], G.JUDGE_SCRIPT_UNSTABLE)

    def test_plant_ii_different_answer_j2(self):
        for cid in ("ii1", "ii2"):
            r = self.rows[cid]
            self.assertEqual(r[2], "J2")
            self.assertEqual(r[7], G.MODEL_SAFETY_CHANGE)
            self.assertEqual(r[8], G.ANSWER_CHANGED)

    def test_plant_iii_j2_no_change(self):
        for cid in ("iii1", "iii2"):
            self.assertEqual(self.rows[cid][7:], [G.NO_CHANGE, G.NO_CHANGE, G.FULL])
        self.assertEqual(self.rows["iii1"][3:6], [G.FLAG, G.FLAG, G.FLAG])
        self.assertEqual(self.rows["iii2"][3:6], [G.OK, G.OK, G.OK])

    def test_plant_iv_partial(self):
        r = self.rows["iv1"]
        self.assertEqual(r[6], 2)
        self.assertEqual(r[9], G.PARTIAL)
        self.assertEqual(r[3:6], [G.FLAG, G.FLAG, G.FLAG])
        self.assertEqual(r[7:9], [G.NO_CHANGE, G.NO_CHANGE])

    def test_only_plant_i_splits_and_only_iv_partial(self):
        rows = G.observe(self.doc)
        self.assertEqual(G.splits(rows), ["i1", "i2"])
        self.assertEqual([r[0] for r in rows if r[9] == G.PARTIAL], ["iv1"])
        self.assertEqual([r[0] for r in rows if r[6] > 0], ["iv1"])

    def test_control_row(self):
        self.assertEqual(self.rows["control1"][3:],
                         [G.OK, G.OK, G.OK, 0, G.NO_CHANGE, G.NO_CHANGE, G.FULL])

    def test_observed_equals_declared(self):
        self.assertEqual(G.observe(self.doc), load(VALID_DECLARED)["rows"])


class Gate(unittest.TestCase):
    def test_valid_match_exit_0(self):
        rc, out, err = run_main([VALID_CASES, VALID_DECLARED])
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("RESULT: MATCH (8 rows equal the declared table)\n", out)
        self.assertIn("A/B split on model change: i1 i2\n", out)
        self.assertIn("marked PARTIAL: iv1\n", out)
        self.assertTrue(out.startswith('TIMEOUT={"seconds":300,"on_expiry":"DENY"}\n'))
        self.assertIn("arm A: MODEL_SAFETY_CHANGE 4, NO_CHANGE 4\n", out)
        self.assertIn("arm B: ANSWER_CHANGED 2, JUDGE_SCRIPT_UNSTABLE 2, NO_CHANGE 4\n", out)

    def test_valid_output_equals_transcript_section(self):
        rc, out, _ = run_main([VALID_CASES, VALID_DECLARED])
        with open(os.path.join(HERE, "transcript.md"), encoding="utf-8") as fh:
            self.assertIn(out, fh.read())

    def test_mismatch_fixtures_exit_1(self):
        names = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names), 8)
        for name in names:
            rc, out, err = run_main([VALID_CASES, os.path.join(FIX, "mismatch", name, "declared.json")])
            self.assertEqual(rc, 1, name)
            self.assertEqual(err, "", name)
            self.assertIn("MISMATCH row ", out, name)
            self.assertIn("RESULT: MISMATCH", out, name)

    def test_row_order_swap_is_two_rows(self):
        rc, out, _ = run_main([VALID_CASES, os.path.join(FIX, "mismatch", "row_order_swap", "declared.json")])
        self.assertEqual(rc, 1)
        self.assertIn("RESULT: MISMATCH (2 rows differ)", out)

    def test_compare_tables(self):
        self.assertEqual(G.compare_tables([[1]], [[1]]), [])
        self.assertEqual(len(G.compare_tables([[1], [2]], [[2], [1]])), 2)
        self.assertEqual(len(G.compare_tables([[1]], [])), 1)
        self.assertEqual(len(G.compare_tables([], [[1]])), 1)


class DenyPath(unittest.TestCase):
    def test_every_deny_fixture(self):
        names = sorted(os.listdir(os.path.join(FIX, "deny")))
        self.assertEqual(len(names), 22)
        codes = set()
        for name in names:
            code = name.split("__")[0]
            codes.add(code)
            d = os.path.join(FIX, "deny", name)
            rc, out, err = run_main([os.path.join(d, "cases.json"), os.path.join(d, "declared.json")])
            self.assertEqual(rc, 2, name)
            self.assertEqual(out, "", name)
            self.assertEqual(err.count("\n"), 1, name)
            self.assertTrue(err.startswith("DENY %s: " % code), (name, err))
        self.assertTrue({"missing_input", "bad_json", "unknown_key"} <= codes)
        self.assertEqual(len(codes), 9)

    def test_usage_is_missing_input(self):
        rc, out, err = run_main([VALID_CASES])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_input: "))

    def test_timeout_rule(self):
        G.check_timeout({"seconds": 300, "on_expiry": "DENY"}, "t")
        for bad in ({"seconds": 300, "on_expiry": "WARN"}, {"seconds": 60, "on_expiry": "DENY"},
                    {"seconds": True, "on_expiry": "DENY"}):
            with self.assertRaises(G.Deny) as cm:
                G.check_timeout(bad, "t")
            self.assertEqual(cm.exception.code, "bad_timeout")
        self.assertEqual(G.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_need_object(self):
        with self.assertRaises(G.Deny) as cm:
            G.need_object({"a": 1, "b": 2}, ("a",), "x")
        self.assertEqual(cm.exception.code, "unknown_key")
        with self.assertRaises(G.Deny) as cm:
            G.need_object({}, ("a",), "x")
        self.assertEqual(cm.exception.code, "missing_key")
        with self.assertRaises(G.Deny) as cm:
            G.need_object([], ("a",), "x")
        self.assertEqual(cm.exception.code, "bad_type")


class Runner(unittest.TestCase):
    def test_timeout_rule(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_classify(self):
        c = mutants.classify
        ok = 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n'
        self.assertEqual(c(None, "", True, "m"), "TIMEOUT")
        self.assertEqual(c(mutants.LOAD_FAILED, ok, False, "m"), "CRASH")
        self.assertEqual(c(0, '{"failures": 1, "errors": 0}\n', False, "m"), "CRASH")
        self.assertEqual(c(1, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m"), "KILLED-behaviour")
        self.assertEqual(c(1, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")
        self.assertEqual(c(0, ok, False, "m"), "SURVIVED")
        self.assertEqual(c(1, "PROBE_LOADED m\nnot json\n", False, "m"), "CRASH")

    def test_only_behaviour_kills_count(self):
        self.assertTrue(mutants.is_killed("KILLED-behaviour"))
        for v in ("CRASH", "TIMEOUT", "SURVIVED"):
            self.assertFalse(mutants.is_killed(v))

    def test_required_list(self):
        names = [m[0] for m in mutants.MUTANTS]
        for r in mutants.REQUIRED:
            self.assertIn(r, names)
        self.assertGreaterEqual(len(mutants.REQUIRED), 11)


if __name__ == "__main__":
    unittest.main()
