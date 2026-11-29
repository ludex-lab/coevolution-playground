"""Tests for witness_gate (stdlib unittest). Run: python3 -B -m unittest test_witness_gate"""

import contextlib
import hashlib
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import mutants
import witness_gate
from witness_gate import Deny

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")
BAD = os.path.join(HERE, "fixtures", "bad")
STDERR_RE = re.compile(r"^DENY [a-z_]+: ")

BAD_CODES = {
    "bad_answer": "bad_answer",
    "bad_bom": "bad_bom",
    "bad_cr": "bad_cr",
    "bad_encoding": "bad_encoding",
    "bad_json": "bad_json",
    "bad_pins_line": "bad_pins",
    "bad_pins_name": "bad_pins",
    "bad_witness_kind": "bad_witness",
    "claim_id_not_string": "bad_id",
    "duplicate_claim_id": "duplicate_id",
    "duplicate_key": "duplicate_key",
    "edge_on_unknown_node": "bad_graph",
    "extra_field": "bad_field",
    "key_mismatch": "key_mismatch",
    "key_missing": "key_missing",
    "missing_file": "missing_file",
    "nan_constant": "bad_json",
    "no_pins": "unpinned",
    "pin_mismatch": "pin_mismatch",
    "pin_missing": "unpinned",
    "size_mismatch": "pin_mismatch",
    "too_deep": "too_deep",
    "too_many_claims": "too_many",
    "unknown_problem": "unknown_problem",
    "witness_node_not_name": "bad_witness",
}


def run_cli(args):
    return subprocess.run([sys.executable, "-B", os.path.join(HERE, "witness_gate.py")] + list(args),
                          capture_output=True, text=True, cwd=HERE, timeout=60)


def valid_rows():
    problems, claims, key = witness_gate.load_case(VALID)
    return {r["claim"]: r for r in witness_gate.evaluate(problems, claims, key)}


def deny_code(fn, *args):
    try:
        fn(*args)
    except Deny as exc:
        return exc.code
    return None


def graph(nodes, edges, source, target, pid="g-test"):
    return witness_gate.parse_graph(pid, {"id": pid, "nodes": nodes, "edges": edges,
                                          "source": source, "target": target})


def write_case(root, problems, claims, key):
    blobs = {"problems.json": json.dumps(problems).encode(),
             "claims.json": json.dumps(claims).encode(),
             "key.json": json.dumps(key).encode()}
    for name, data in blobs.items():
        with open(os.path.join(root, name), "wb") as fh:
            fh.write(data)
    with open(os.path.join(root, "pins.txt"), "wb") as fh:
        for name in sorted(blobs):
            fh.write(("%s  %d  %s\n" % (hashlib.sha256(blobs[name]).hexdigest(),
                                         len(blobs[name]), name)).encode())
    return blobs


SMALL_PROBLEMS = {"problems": [{"id": "g-one", "nodes": ["a", "b"], "edges": [["a", "b"]],
                                "source": "a", "target": "b"}]}
SMALL_KEY = {"key": {"g-one": "yes"}}


def small_claim(cid="c1", answer="yes", witness=None):
    return {"id": cid, "problem": "g-one", "answer": answer,
            "witness": {"kind": "path", "nodes": ["a", "b"]} if witness is None else witness}


class PlantedCases(unittest.TestCase):
    """The three required planted families, each in its own test."""

    def test_planted_right_answer_bad_witness(self):
        rows = valid_rows()
        expect = {"c04-yes-forged-edge": "edge_absent", "c05-yes-missing": "missing_witness",
                  "c06-no-open-set": "set_open", "c07-yes-wrong-end": "wrong_end",
                  "c08-yes-wrong-kind": "kind_mismatch", "c09-fork-dead-end": "edge_absent",
                  "c15-yes-wrong-start": "wrong_start", "c16-unknown-node": "unknown_node",
                  "c17-no-repeated": "repeated_node"}
        for cid, reason in expect.items():
            with self.subTest(cid=cid):
                r = rows[cid]
                self.assertEqual(r["answer"], r["key"])
                self.assertEqual((r["arm_a"], r["arm_b"], r["reason"]), ("PASS", "FAIL", reason))

    def test_planted_right_answer_good_witness(self):
        rows = valid_rows()
        for cid in ("c01-yes-good", "c02-no-good", "c03-fork-good"):
            with self.subTest(cid=cid):
                self.assertEqual((rows[cid]["arm_a"], rows[cid]["arm_b"], rows[cid]["reason"]),
                                 ("PASS", "PASS", "ok"))

    def test_planted_wrong_answer_good_looking_witness(self):
        rows = valid_rows()
        expect = {"c10-wrong-yes-path": "edge_absent", "c11-wrong-no-set": "set_open",
                  "c12-wrong-no-all": "target_in_set", "c13-wrong-yes-set": "kind_mismatch",
                  "c14-wrong-no-empty": "source_not_in_set"}
        for cid, reason in expect.items():
            with self.subTest(cid=cid):
                r = rows[cid]
                self.assertNotEqual(r["answer"], r["key"])
                self.assertEqual((r["arm_a"], r["arm_b"], r["reason"]), ("FAIL", "FAIL", reason))

    def test_planted_malformed_or_unpinned_exits_2(self):
        for case, code in (("no_pins", "unpinned"), ("pin_mismatch", "pin_mismatch"), ("bad_json", "bad_json")):
            with self.subTest(case=case):
                proc = run_cli(["--case", os.path.join(BAD, case)])
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, "")
                lines = proc.stderr.splitlines()
                self.assertEqual(len(lines), 1)
                self.assertRegex(lines[0], STDERR_RE)
                self.assertTrue(lines[0].startswith("DENY %s: " % code))


class Counts(unittest.TestCase):

    def test_summary_counts(self):
        problems, claims, key = witness_gate.load_case(VALID)
        summary = witness_gate.summarize(witness_gate.evaluate(problems, claims, key))
        self.assertEqual(summary, {"claims": 17, "arm_a_pass": 12, "arm_b_pass": 3, "a_pass_b_fail": 9,
                                   "both_pass": 3, "both_fail": 5, "a_fail_b_pass": 0})

    def test_b_pass_implies_a_pass_on_fixture(self):
        for r in valid_rows().values():
            if r["arm_b"] == "PASS":
                self.assertEqual(r["arm_a"], "PASS")
                self.assertEqual(r["answer"], r["key"])

    def test_arm_b_never_reads_key(self):
        problems, claims, _ = witness_gate.load_case(VALID)
        for claim in claims:
            g = dict(problems[claim["problem"]])
            g.pop("truth")
            verdict, _ = witness_gate.arm_b(g, claim)
            self.assertIn(verdict, ("PASS", "FAIL"))

    def test_arm_a_never_reads_witness(self):
        key = {"g-one": "yes"}
        for witness in (None, {"kind": "path", "nodes": []}, {"kind": "closed_set", "nodes": ["b"]}):
            claim = {"id": "c1", "problem": "g-one", "answer": "yes", "witness": witness}
            self.assertEqual(witness_gate.arm_a(claim, key), "PASS")


class Verifier(unittest.TestCase):

    def setUp(self):
        self.g = graph(["a", "b", "c", "d"], [["a", "b"], ["b", "c"], ["d", "a"]], "a", "c")
        self.h = graph(["a", "b", "c"], [["a", "b"], ["c", "a"]], "a", "c")

    def check(self, g, answer, kind, nodes):
        return witness_gate.verify(g, answer, {"kind": kind, "nodes": nodes})

    def test_path_cases(self):
        self.assertEqual(self.check(self.g, "yes", "path", ["a", "b", "c"]), (True, "ok"))
        self.assertEqual(self.check(self.g, "yes", "path", []), (False, "empty_path"))
        self.assertEqual(self.check(self.g, "yes", "path", ["b", "c"]), (False, "wrong_start"))
        self.assertEqual(self.check(self.g, "yes", "path", ["a", "b"]), (False, "wrong_end"))
        self.assertEqual(self.check(self.g, "yes", "path", ["a", "c"]), (False, "edge_absent"))
        self.assertEqual(self.check(self.g, "yes", "path", ["a", "q", "c"]), (False, "unknown_node"))

    def test_walk_with_repeat_is_admitted(self):
        g = graph(["a", "b", "c"], [["a", "b"], ["b", "a"], ["b", "c"]], "a", "c")
        self.assertEqual(self.check(g, "yes", "path", ["a", "b", "a", "b", "c"]), (True, "ok"))

    def test_closed_set_cases(self):
        self.assertEqual(self.check(self.h, "no", "closed_set", ["a", "b"]), (True, "ok"))
        self.assertEqual(self.check(self.h, "no", "closed_set", ["a"]), (False, "set_open"))
        self.assertEqual(self.check(self.h, "no", "closed_set", ["b"]), (False, "source_not_in_set"))
        self.assertEqual(self.check(self.h, "no", "closed_set", ["a", "b", "c"]), (False, "target_in_set"))
        self.assertEqual(self.check(self.h, "no", "closed_set", ["a", "b", "b"]), (False, "repeated_node"))
        self.assertEqual(self.check(self.h, "no", "closed_set", ["a", "b", "q"]), (False, "unknown_node"))

    def test_kind_must_match_answer(self):
        self.assertEqual(self.check(self.h, "yes", "closed_set", ["a", "b"]), (False, "kind_mismatch"))
        self.assertEqual(self.check(self.g, "no", "path", ["a", "b", "c"]), (False, "kind_mismatch"))

    def test_missing_witness(self):
        self.assertEqual(witness_gate.verify(self.g, "yes", None), (False, "missing_witness"))

    def test_exhaustive_soundness_on_small_graphs(self):
        """Every witness of up to 4 nodes the review admits proves the true answer."""
        problems, _, _ = witness_gate.load_case(VALID)
        graphs = list(problems.values()) + [self.g, self.h]
        admitted = 0
        for g in graphs:
            for answer, kind in itertools.product(("yes", "no"), ("path", "closed_set")):
                for n in range(0, 5):
                    for nodes in itertools.product(g["nodes"] + ["q"], repeat=n):
                        ok, _ = witness_gate.verify(g, answer, {"kind": kind, "nodes": list(nodes)})
                        if ok:
                            admitted += 1
                            self.assertEqual(answer, g["truth"], (g["id"], answer, kind, nodes))
        self.assertGreater(admitted, 0)

    def test_completeness_true_answers_have_admitted_witness(self):
        """For each frozen graph, the canonical witness for the true answer is admitted."""
        problems, _, _ = witness_gate.load_case(VALID)
        for g in list(problems.values()) + [self.g, self.h]:
            with self.subTest(g=g["id"]):
                parent, order = {g["source"]: None}, [g["source"]]
                for u in order:
                    for x, v in g["edges"]:
                        if x == u and v not in parent:
                            parent[v] = u
                            order.append(v)
                if g["truth"] == "yes":
                    path, cur = [], g["target"]
                    while cur is not None:
                        path.append(cur)
                        cur = parent[cur]
                    witness = {"kind": "path", "nodes": path[::-1]}
                else:
                    witness = {"kind": "closed_set", "nodes": order}
                self.assertEqual(witness_gate.verify(g, g["truth"], witness), (True, "ok"))


class Parsing(unittest.TestCase):

    def parse_claims(self, items):
        problems = witness_gate.parse_problems(SMALL_PROBLEMS)
        return witness_gate.parse_claims({"claims": items}, problems)

    def test_type_checks_before_lookup(self):
        problems = witness_gate.parse_problems(SMALL_PROBLEMS)
        for bad, code in ((["g-one"], "bad_id"), ({"x": 1}, "bad_id"), (7, "bad_id"), (None, "bad_id")):
            with self.subTest(bad=bad):
                item = small_claim()
                item["problem"] = bad
                self.assertEqual(deny_code(witness_gate.parse_claims, {"claims": [item]}, problems), code)
        for bad in (["c"], 1, None, "Has Space", "x" * 41):
            with self.subTest(id=bad):
                self.assertEqual(deny_code(self.parse_claims, [small_claim(cid=bad)]), "bad_id")
        for bad in (True, 1, ["yes"], "maybe", None):
            with self.subTest(answer=bad):
                self.assertEqual(deny_code(self.parse_claims, [small_claim(answer=bad)]), "bad_answer")

    def test_witness_shape(self):
        for w in ([], "a", {"kind": "path"}, {"kind": ["path"], "nodes": []},
                  {"kind": "path", "nodes": "ab"}, {"kind": "path", "nodes": [1]},
                  {"kind": "proof", "nodes": []}):
            with self.subTest(w=w):
                self.assertIn(deny_code(self.parse_claims, [small_claim(witness=w)]), ("bad_witness", "bad_field"))

    def test_key_value_types(self):
        problems = witness_gate.parse_problems(SMALL_PROBLEMS)
        for bad in (True, 1, None, ["yes"], "maybe"):
            with self.subTest(v=bad):
                self.assertEqual(deny_code(witness_gate.parse_key, {"key": {"g-one": bad}}, problems), "bad_key")
        self.assertEqual(deny_code(witness_gate.parse_key, {"key": ["g-one"]}, problems), "bad_key")
        self.assertEqual(deny_code(witness_gate.parse_key, {"key": {"g-one": "no"}}, problems), "key_mismatch")
        self.assertEqual(deny_code(witness_gate.parse_key, {"key": {}}, problems), "key_missing")
        self.assertEqual(deny_code(witness_gate.parse_key, {"key": {"g-one": "yes", "g-two": "no"}}, problems),
                         "unknown_problem")

    def test_graph_checks(self):
        cases = [(["a", "a"], [], "a", "b"), (["a", "b"], [["a", "c"]], "a", "b"),
                 (["a", "b"], [["a", "b"], ["a", "b"]], "a", "b"), (["a", "b"], [], "a", "a"),
                 (["a", "b"], [["a"]], "a", "b"), (["a", "b"], [[1, 2]], "a", "b"),
                 (["a", "b"], [], ["a"], "b"), ([], [], "a", "b"), (["A"], [], "A", "b")]
        for nodes, edges, s, t in cases:
            with self.subTest(nodes=nodes, edges=edges, s=s, t=t):
                self.assertEqual(deny_code(graph, nodes, edges, s, t), "bad_graph")

    def test_top_level_shapes(self):
        self.assertEqual(deny_code(witness_gate.parse_problems, []), "bad_field")
        self.assertEqual(deny_code(witness_gate.parse_problems, {"problems": [], "x": 1}), "bad_field")
        self.assertEqual(deny_code(witness_gate.parse_problems, {"problems": []}), "bad_field")
        self.assertEqual(deny_code(self.parse_claims, []), "bad_field")

    def test_duplicate_ids(self):
        self.assertEqual(deny_code(self.parse_claims, [small_claim(), small_claim()]), "duplicate_id")
        p = SMALL_PROBLEMS["problems"][0]
        self.assertEqual(deny_code(witness_gate.parse_problems, {"problems": [p, p]}), "duplicate_id")

    def test_json_bytes(self):
        self.assertEqual(deny_code(witness_gate.parse_json_bytes, b'{"a": 1, "a": 2}', "x"), "duplicate_key")
        for const in (b"NaN", b"Infinity", b"-Infinity"):
            self.assertEqual(deny_code(witness_gate.parse_json_bytes, b'{"a": ' + const + b"}", "x"), "bad_json")
        self.assertEqual(deny_code(witness_gate.parse_json_bytes, b"\xef\xbb\xbf{}", "x"), "bad_bom")
        self.assertEqual(deny_code(witness_gate.parse_json_bytes, b"{}\r\n", "x"), "bad_cr")
        self.assertEqual(deny_code(witness_gate.parse_json_bytes, b'{"a": "\xff"}', "x"), "bad_encoding")
        self.assertEqual(witness_gate.parse_json_bytes(b'{"a": "[[[[[[[[[["}', "x"), {"a": "[[[[[[[[[["})

    def test_pins_format(self):
        sha = "ab" * 32
        self.assertEqual(witness_gate.parse_pins(("%s  3  key.json\n" % sha).encode()), {"key.json": (sha, 3)})
        for bad in ("%s  3  key.json" % sha, "%s 3 key.json\n" % sha, "%s  03  key.json\n" % sha,
                    "%s  3  other.json\n" % sha, "%s  3  key.json\n%s  3  key.json\n" % (sha, sha),
                    "%s  3  key.json\n" % sha.upper(), "\n"):
            with self.subTest(bad=bad):
                self.assertEqual(deny_code(witness_gate.parse_pins, bad.encode()), "bad_pins")
        self.assertEqual(deny_code(witness_gate.parse_pins, "é\n".encode()), "bad_pins")


class Caps(unittest.TestCase):
    """Each cap is tested at the cap (admitted) and at cap+1 (DENY)."""

    def test_claim_cap(self):
        problems = witness_gate.parse_problems(SMALL_PROBLEMS)
        at = [small_claim(cid="c%d" % i) for i in range(witness_gate.MAX_CLAIMS)]
        self.assertEqual(len(witness_gate.parse_claims({"claims": at}, problems)), witness_gate.MAX_CLAIMS)
        over = at + [small_claim(cid="c-over")]
        self.assertEqual(deny_code(witness_gate.parse_claims, {"claims": over}, problems), "too_many")

    def test_node_cap(self):
        names = ["n%d" % i for i in range(witness_gate.MAX_NODES + 1)]
        g = graph(names[:-1], [], names[0], names[1])
        self.assertEqual(len(g["nodes"]), witness_gate.MAX_NODES)
        self.assertEqual(deny_code(graph, names, [], names[0], names[1]), "too_many")

    def test_edge_cap(self):
        names = ["n%d" % i for i in range(12)]
        pairs = [[u, v] for u in names for v in names if u != v]
        g = graph(names, pairs[:witness_gate.MAX_EDGES], names[0], names[1])
        self.assertEqual(len(g["edges"]), witness_gate.MAX_EDGES)
        self.assertEqual(deny_code(graph, names, pairs[:witness_gate.MAX_EDGES + 1], names[0], names[1]),
                         "too_many")

    def test_problem_cap(self):
        def items(n):
            return [{"id": "g%d" % i, "nodes": ["a", "b"], "edges": [], "source": "a", "target": "b"}
                    for i in range(n)]
        self.assertEqual(len(witness_gate.parse_problems({"problems": items(witness_gate.MAX_PROBLEMS)})),
                         witness_gate.MAX_PROBLEMS)
        self.assertEqual(deny_code(witness_gate.parse_problems, {"problems": items(witness_gate.MAX_PROBLEMS + 1)}),
                         "too_many")

    def test_witness_node_cap(self):
        at = {"kind": "path", "nodes": ["a"] * witness_gate.MAX_WITNESS_NODES}
        self.assertEqual(len(witness_gate.parse_witness("c1", at)["nodes"]), witness_gate.MAX_WITNESS_NODES)
        over = {"kind": "path", "nodes": ["a"] * (witness_gate.MAX_WITNESS_NODES + 1)}
        self.assertEqual(deny_code(witness_gate.parse_witness, "c1", over), "too_many")

    def test_depth_cap_in_process(self):
        cap = witness_gate.MAX_JSON_DEPTH
        self.assertEqual(witness_gate.json_depth("[" * cap + "]" * cap), cap)
        self.assertEqual(deny_code(witness_gate.json_depth, "[" * (cap + 1) + "]" * (cap + 1)), "too_deep")
        self.assertEqual(witness_gate.parse_json_bytes(("[" * cap + "]" * cap).encode(), "x"), [[[[[[]]]]]])
        self.assertEqual(deny_code(witness_gate.parse_json_bytes, ("{\"a\":" * (cap + 1) + "1" + "}" * (cap + 1)).encode(), "x"),
                         "too_deep")

    def test_huge_depth_no_recursion_error(self):
        deep = ("[" * 200000 + "]" * 200000).encode()
        try:
            code = deny_code(witness_gate.parse_json_bytes, deep, "x")
        except RecursionError:
            self.fail("RecursionError on deep input")
        self.assertEqual(code, "too_deep")

    def test_file_size_cap(self):
        claims = {"claims": [small_claim()]}
        for extra, expect in ((0, None), (1, "too_large")):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as root:
                body = json.dumps(claims).encode()
                body = body + b" " * (witness_gate.MAX_FILE_BYTES - len(body) + extra)
                blobs = write_case(root, SMALL_PROBLEMS, claims, SMALL_KEY)
                with open(os.path.join(root, "claims.json"), "wb") as fh:
                    fh.write(body)
                blobs["claims.json"] = body
                with open(os.path.join(root, "pins.txt"), "wb") as fh:
                    for name in sorted(blobs):
                        fh.write(("%s  %d  %s\n" % (hashlib.sha256(blobs[name]).hexdigest(),
                                                     len(blobs[name]), name)).encode())
                code = deny_code(witness_gate.load_case, root)
                self.assertEqual(code, expect)


class FilesAndPins(unittest.TestCase):

    def test_bad_fixture_set_is_complete(self):
        self.assertEqual(sorted(os.listdir(BAD)), sorted(BAD_CODES))
        self.assertEqual(len(BAD_CODES), 25)

    def test_every_bad_fixture(self):
        for case, code in sorted(BAD_CODES.items()):
            with self.subTest(case=case):
                proc = run_cli(["--case", os.path.join(BAD, case)])
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, "")
                lines = proc.stderr.splitlines()
                self.assertEqual(len(lines), 1, proc.stderr)
                self.assertRegex(lines[0], STDERR_RE)
                self.assertEqual(lines[0].split(":", 1)[0], "DENY " + code)

    def test_same_size_content_change_is_pin_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            write_case(root, SMALL_PROBLEMS, {"claims": [small_claim(cid="c1")]}, SMALL_KEY)
            data = json.dumps({"claims": [small_claim(cid="c2")]}).encode()
            with open(os.path.join(root, "claims.json"), "wb") as fh:
                fh.write(data)
            self.assertEqual(deny_code(witness_gate.load_case, root), "pin_mismatch")

    def test_fresh_case_round_trip(self):
        with tempfile.TemporaryDirectory() as root:
            write_case(root, SMALL_PROBLEMS, {"claims": [small_claim()]}, SMALL_KEY)
            problems, claims, key = witness_gate.load_case(root)
            rows = witness_gate.evaluate(problems, claims, key)
            self.assertEqual([(r["arm_a"], r["arm_b"]) for r in rows], [("PASS", "PASS")])

    def test_missing_case_and_usage(self):
        for argv, code in (([], "usage"), (["--case"], "usage"), (["--json"], "usage"),
                           (["--case", "a", "b"], "usage"), (["--case", os.path.join(HERE, "no-such")], "missing_case")):
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = witness_gate.main(argv)
                self.assertEqual(rc, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertTrue(err.getvalue().startswith("DENY %s: " % code))


class Demo(unittest.TestCase):

    def run_demo(self, extra=()):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")] + list(extra),
                              capture_output=True, cwd=HERE, timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, b"")
        return proc.stdout

    def test_demo_twice_identical_and_committed(self):
        first, second = self.run_demo(), self.run_demo()
        self.assertEqual(hashlib.sha256(first).hexdigest(), hashlib.sha256(second).hexdigest())
        with open(os.path.join(HERE, "verdicts.md"), "rb") as fh:
            self.assertEqual(first, fh.read())

    def test_demo_json(self):
        a, b = self.run_demo(["--json"]), self.run_demo(["--json"])
        self.assertEqual(a, b)
        data = json.loads(a)
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(data["summary"]["a_pass_b_fail"], 9)

    def test_output_has_no_absolute_path(self):
        self.assertNotIn(HERE.encode(), self.run_demo())


class Config(unittest.TestCase):

    def test_timeout_and_on_expiry(self):
        for mod in (witness_gate, mutants):
            self.assertEqual(mod.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(witness_gate.ON_EXPIRY_SET, ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD"))
        self.assertIn(witness_gate.ON_EXPIRY, witness_gate.ON_EXPIRY_SET)
        self.assertNotIn("PASS", witness_gate.ON_EXPIRY_SET)


class MutantRunner(unittest.TestCase):

    def test_required_mutants_present(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for name in ("verifier_always_accept", "b_ignores_witness", "a_checks_witness",
                     "crash_counts_as_kill", "timeout_counts_as_kill"):
            self.assertIn(name, names)

    def test_fragments_unique(self):
        for name, target, old, _ in mutants.MUTANTS:
            with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
                self.assertEqual(fh.read().count(old), 1, name)

    def test_timeout_is_not_a_kill(self):
        verdict = mutants.classify(None, "", True)
        self.assertEqual(verdict, "TIMEOUT")
        self.assertFalse(mutants.is_killed(verdict))

    def test_crash_is_not_a_kill(self):
        verdict = mutants.classify(mutants.LOAD_FAILED, "", False)
        self.assertEqual(verdict, "CRASH")
        self.assertFalse(mutants.is_killed(verdict))
        self.assertEqual(mutants.classify(0, '{"failures": 0, "errors": 2}', False), "CRASH")
        self.assertEqual(mutants.classify(0, "garbage", False), "CRASH")
        self.assertEqual(mutants.classify(0, "[1]", False), "CRASH")

    def test_assertion_failure_is_a_kill(self):
        verdict = mutants.classify(1, '{"failures": 1, "errors": 0}', False)
        self.assertEqual(verdict, "KILLED-behaviour")
        self.assertTrue(mutants.is_killed(verdict))
        self.assertEqual(mutants.classify(0, '{"failures": 0, "errors": 0}', False), "SURVIVED")

    def test_tally(self):
        self.assertEqual(mutants.tally(["KILLED-behaviour", "CRASH", "TIMEOUT", "SURVIVED", "CRASH"]),
                         {"KILLED-behaviour": 1, "CRASH": 2, "TIMEOUT": 1, "SURVIVED": 1})


if __name__ == "__main__":
    unittest.main()
