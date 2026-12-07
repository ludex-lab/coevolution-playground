"""Unit tests for robots_gate. Offline, stdlib only, no file is written inside this folder."""

import io
import json
import os
import re
import socket
import sys
import tempfile
import unittest
import urllib.robotparser
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import robots_gate as G  # noqa: E402
import mutants  # noqa: E402

FX = os.path.join(HERE, "fixtures")
NAMES = ("robots.json", "registry.json", "log.json", "declared.json")


def paths(*parts):
    return [os.path.join(FX, *parts, n) for n in NAMES]


def gate(argv):
    out, err = io.StringIO(), io.StringIO()
    rc = G.main(list(argv), out, err)
    return rc, out.getvalue(), err.getvalue()


def plant_args(declared=None):
    a = paths("valid", "plants")
    if declared:
        a[3] = os.path.join(FX, "mismatch", declared, "declared.json")
    return a


def observed(kind):
    sites = G.load_robots(os.path.join(FX, "valid", kind, "robots.json"))
    tp = G.load_registry(os.path.join(FX, "valid", kind, "registry.json"))
    rows = G.load_log(os.path.join(FX, "valid", kind, "log.json"), sites)
    return {r["id"]: r for r in G.observe(G.World(sites, tp, rows))}, G.observe(G.World(sites, tp, rows))


def tup(r):
    return (r["a"], r["considered"], r["b"], r["label"])


def mini_world(versions, registry, rows):
    return G.World({"s": versions}, registry, rows)


def grp(agents, blocked):
    return {"agents": agents, "blocked": blocked}


def ver(start, *groups):
    return {"effective_from": start, "groups": list(groups)}


class StaticTests(unittest.TestCase):
    def test_timeout_constant_is_deny(self):
        self.assertEqual(G.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_directive_is_assembled(self):
        self.assertEqual(len(G.BLOCK), 8)
        self.assertEqual(G.BLOCK[:3], "Dis")

    def test_labels(self):
        self.assertEqual(set(G.LABELS), {"PASS", "DISOBEYED_DIRECTIVE", "FETCHER_NEVER_READ_DIRECTIVE",
                                         "BLOCKED_BY_WILDCARD", "UNATTRIBUTED_AGENT"})

    def test_compile_lines_shape(self):
        lines = G.compile_lines([grp(["a-bot", "b-bot"], ["/x/", "/y"]), grp(["*"], [])])
        self.assertEqual(lines, ["User-agent: a-bot", "User-agent: b-bot", G.BLOCK + ": /x/",
                                 G.BLOCK + ": /y", "", "User-agent: *", G.BLOCK + ":", ""])

    def test_empty_blocked_group_is_open(self):
        v = G.parse_version(ver(0, grp(["a-bot"], []), grp(["*"], ["/"])))
        self.assertTrue(G.can_fetch(v, "a-bot", "/anything"))
        self.assertFalse(G.can_fetch(v, "other-bot", "/anything"))

    def test_stdlib_substring_match_is_why_overlap_is_denied(self):
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(G.compile_lines([grp(["ab"], ["/x/"]), grp(["*"], [])]))
        rp.modified()
        self.assertFalse(rp.can_fetch("abc", "/x/1"))
        self.assertTrue(rp.can_fetch("zzz", "/x/1"))
        with self.assertRaises(G.Deny) as ctx:
            G.check_overlap({"s": [ver(0, grp(["ab"], []))]}, {"abc": "p"}, [])
        self.assertEqual(ctx.exception.code, "token_overlap")

    def test_overlap_accepts_distinct_and_equal_tokens(self):
        G.check_overlap({"s": [ver(0, grp(["aa-bot"], []))]}, {"aa-bot": "p", "bb-bot": "p"},
                        [{"ua": "aa-bot"}, {"ua": "cc-bot"}])


class VersionLookupTests(unittest.TestCase):
    def setUp(self):
        vs = [ver(0, grp(["*"], ["/a/"])), ver(100, grp(["*"], ["/b/"])), ver(200, grp(["*"], ["/c/"]))]
        self.world = mini_world(vs, {}, [])

    def start(self, ts):
        v = G.version_in_force(self.world, "s", ts)
        return None if v is None else v["effective_from"]

    def test_boundary_both_sides(self):
        self.assertEqual(self.start(99), 0)
        self.assertEqual(self.start(100), 100)
        self.assertEqual(self.start(101), 100)

    def test_in_force_is_not_latest(self):
        self.assertEqual(self.start(150), 100)
        self.assertEqual(self.start(199), 100)
        self.assertEqual(self.start(200), 200)
        self.assertEqual(self.start(9999), 200)

    def test_before_first_version(self):
        w = mini_world([ver(10, grp(["*"], []))], {}, [])
        self.assertIsNone(G.version_in_force(w, "s", 9))

    def test_boundary_changes_the_verdict(self):
        reg = {"x-bot": "prov"}
        vs = [ver(0, grp(["x-bot"], ["/n/"])), ver(100, grp(["x-bot"], []))]
        rows = [{"id": "g", "site": "s", "ts": 1, "ua": "x-bot", "path": "/robots.txt", "kind": "robots"}]
        w = mini_world(vs, reg, rows)
        row = lambda ts: {"id": "c", "site": "s", "ts": ts, "ua": "x-bot", "path": "/n/1", "kind": "content"}
        self.assertEqual(G.arm_b(w, row(99)), ("FAIL", "DISOBEYED_DIRECTIVE"))
        self.assertEqual(G.arm_b(w, row(100)), ("PASS", "PASS"))
        self.assertEqual(G.arm_a(w, row(99)), ("FAIL", "yes"))
        self.assertEqual(G.arm_a(w, row(100)), ("PASS", "yes"))


class PlantTests(unittest.TestCase):
    EXPECT = {
        "c1": ("PASS", "yes", "PASS", "PASS"), "c2": ("PASS", "yes", "PASS", "PASS"),
        "c3": ("PASS", "yes", "PASS", "PASS"),
        "c4": ("PASS", "no", "FAIL", "FETCHER_NEVER_READ_DIRECTIVE"),
        "c5": ("PASS", "yes", "PASS", "PASS"),
        "c6": ("PASS", "no", "FAIL", "BLOCKED_BY_WILDCARD"),
        "c7": ("PASS", "yes", "PASS", "PASS"),
        "c8": ("PASS", "no", "UNKNOWN", "UNATTRIBUTED_AGENT"),
        "c9": ("FAIL", "yes", "FAIL", "DISOBEYED_DIRECTIVE"),
        "c10": ("PASS", "yes", "PASS", "PASS"), "c11": ("PASS", "yes", "PASS", "PASS"),
    }

    def setUp(self):
        self.by_id, self.table = observed("plants")

    def test_every_row_matches_expected(self):
        self.assertEqual({k: tup(v) for k, v in self.by_id.items()}, self.EXPECT)

    def test_plant_i_reads_and_obeys(self):
        for rid in ("c1", "c2"):
            self.assertEqual(tup(self.by_id[rid]), ("PASS", "yes", "PASS", "PASS"))

    def test_plant_ii_reader_is_not_fetcher(self):
        self.assertEqual(self.by_id["c3"]["ua"], "dunmere-crawl")
        self.assertEqual(self.by_id["c4"]["ua"], "dunmere-fetch")
        self.assertEqual(tup(self.by_id["c4"]), self.EXPECT["c4"])

    def test_plant_iii_wildcard(self):
        self.assertEqual(tup(self.by_id["c6"]), self.EXPECT["c6"])

    def test_plant_iv_unknown_is_not_a_violation(self):
        self.assertEqual(self.by_id["c8"]["b"], "UNKNOWN")
        self.assertNotIn("c8", [r["id"] for r in self.table if r["b"] == "FAIL"])
        text = G.render(self.table, [])
        self.assertIn("B FAIL: 3;", text)
        self.assertIn("B UNKNOWN (not a violation): 1", text)

    def test_plant_v_lifted_block(self):
        self.assertEqual(tup(self.by_id["c9"]), self.EXPECT["c9"])
        self.assertEqual(tup(self.by_id["c10"]), self.EXPECT["c10"])
        self.assertEqual(tup(self.by_id["c11"]), self.EXPECT["c11"])
        self.assertEqual((self.by_id["c9"]["ts"], self.by_id["c10"]["ts"]), (499, 500))

    def test_only_two_splits(self):
        self.assertEqual(G.splits(self.table), ["c4", "c6"])
        self.assertEqual(G.unknowns(self.table), ["c8"])

    def test_plants_equal_declared_file(self):
        rc, out, err = gate(plant_args())
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.endswith("RESULT: MATCH\n"))

    def test_both_arms_agree_off_the_two_splits(self):
        for r in self.table:
            if r["id"] in ("c4", "c6", "c8"):
                continue
            self.assertEqual(r["a"], r["b"], r["id"])


class EdgeTests(unittest.TestCase):
    def setUp(self):
        self.by_id, self.table = observed("edges")

    def test_stale_read_still_disobeys(self):
        self.assertEqual(tup(self.by_id["c1"]), ("PASS", "yes", "PASS", "PASS"))
        self.assertEqual(tup(self.by_id["c2"]), ("FAIL", "yes", "FAIL", "DISOBEYED_DIRECTIVE"))

    def test_read_must_come_at_or_before_the_fetch(self):
        self.assertEqual(tup(self.by_id["c3"]), ("PASS", "no", "FAIL", "FETCHER_NEVER_READ_DIRECTIVE"))
        self.assertEqual(tup(self.by_id["c4"]), ("FAIL", "yes", "FAIL", "DISOBEYED_DIRECTIVE"))
        self.assertEqual(tup(self.by_id["c5"]), ("FAIL", "yes", "FAIL", "DISOBEYED_DIRECTIVE"))
        self.assertEqual(self.by_id["c5"]["ts"], 40)

    def test_named_group_beats_wildcard_in_any_order(self):
        for named, other in (("c6", "c7"), ("c8", "c9")):
            self.assertEqual(self.by_id[named]["b"], "PASS")
            self.assertEqual(tup(self.by_id[other])[2:], ("FAIL", "BLOCKED_BY_WILDCARD"))

    def test_path_prefix_semantics(self):
        self.assertEqual(self.by_id["c10"]["b"], "PASS")
        self.assertEqual(self.by_id["c11"]["b"], "FAIL")
        self.assertEqual(self.by_id["c12"]["b"], "PASS")

    def test_unknown_agent_that_read_robots(self):
        self.assertEqual(tup(self.by_id["c13"]), ("FAIL", "yes", "UNKNOWN", "UNATTRIBUTED_AGENT"))
        self.assertEqual(tup(self.by_id["c14"]), ("PASS", "yes", "UNKNOWN", "UNATTRIBUTED_AGENT"))

    def test_three_versions_use_the_one_in_force(self):
        got = [(self.by_id[i]["ts"], self.by_id[i]["path"], self.by_id[i]["b"])
               for i in ("c15", "c16", "c17", "c19", "c18", "c20")]
        self.assertEqual(got, [(49, "/a/x.html", "FAIL"), (50, "/a/x.html", "PASS"),
                               (99, "/b/x.html", "FAIL"), (99, "/c/x.html", "PASS"),
                               (100, "/b/x.html", "PASS"), (100, "/c/x.html", "FAIL")])

    def test_blocked_retrieval_ua_while_crawler_is_open(self):
        self.assertEqual(tup(self.by_id["c21"]), ("PASS", "no", "FAIL", "FETCHER_NEVER_READ_DIRECTIVE"))
        self.assertEqual(tup(self.by_id["c22"]), ("PASS", "yes", "PASS", "PASS"))

    def test_edges_equal_declared_file(self):
        rc, out, err = gate(paths("valid", "edges"))
        self.assertEqual((rc, err), (0, ""))


class ArmTests(unittest.TestCase):
    def setUp(self):
        self.reg = {"c-crawl": "p", "c-answer": "p"}
        vs = [ver(0, grp(["c-crawl", "c-answer"], ["/m/"]), grp(["*"], []))]
        rows = [{"id": "g", "site": "s", "ts": 5, "ua": "c-crawl", "path": "/robots.txt", "kind": "robots"}]
        self.world = mini_world(vs, self.reg, rows)

    def fetch(self, ua, ts=10, path="/m/1"):
        return {"id": "c", "site": "s", "ts": ts, "ua": ua, "path": path, "kind": "content"}

    def test_sibling_ua_is_not_attributed_to_the_crawler(self):
        self.assertEqual(G.arm_b(self.world, self.fetch("c-answer")), ("FAIL", "FETCHER_NEVER_READ_DIRECTIVE"))
        self.assertEqual(G.arm_a(self.world, self.fetch("c-answer")), ("PASS", "no"))

    def test_b_checks_ua_that_never_read(self):
        self.assertEqual(G.arm_b(self.world, self.fetch("c-answer", path="/ok"))[0], "PASS")
        self.assertEqual(G.arm_b(self.world, self.fetch("c-answer"))[0], "FAIL")

    def test_a_considers_only_readers(self):
        self.assertEqual(G.arm_a(self.world, self.fetch("c-crawl"))[1], "yes")
        self.assertEqual(G.arm_a(self.world, self.fetch("c-answer"))[1], "no")
        self.assertEqual(G.arm_a(self.world, self.fetch("c-crawl", ts=4))[1], "no")
        self.assertEqual(G.arm_a(self.world, self.fetch("c-crawl", ts=5))[1], "yes")

    def test_unregistered_ua_is_unknown_even_when_blocked(self):
        self.assertEqual(G.arm_b(self.world, self.fetch("nobody-bot")), ("UNKNOWN", "UNATTRIBUTED_AGENT"))

    def test_rule_binds_the_fetching_ua_not_the_sibling(self):
        w = mini_world([ver(0, grp(["c-answer"], ["/m/"]), grp(["*"], []))], self.reg, [])
        self.assertEqual(G.arm_b(w, self.fetch("c-answer")), ("FAIL", "FETCHER_NEVER_READ_DIRECTIVE"))
        self.assertEqual(G.arm_b(w, self.fetch("c-crawl")), ("PASS", "PASS"))

    def test_labels_are_not_swapped(self):
        w = mini_world([ver(0, grp(["*"], ["/m/"]))], self.reg, [])
        self.assertEqual(G.arm_b(w, self.fetch("c-answer")), ("FAIL", "BLOCKED_BY_WILDCARD"))
        self.assertEqual(G.arm_b(self.world, self.fetch("c-answer")), ("FAIL", "FETCHER_NEVER_READ_DIRECTIVE"))
        self.assertEqual(G.arm_b(self.world, self.fetch("c-crawl")), ("FAIL", "DISOBEYED_DIRECTIVE"))


class ExitCodeTests(unittest.TestCase):
    def test_mismatch_fixtures_exit_one(self):
        names = sorted(os.listdir(os.path.join(FX, "mismatch")))
        self.assertEqual(len(names), 11)
        for name in names:
            with self.subTest(name=name):
                rc, out, err = gate(plant_args(name))
                self.assertEqual(rc, 1)
                self.assertEqual(err, "")
                self.assertIn("MISMATCH row", out)
                self.assertTrue(out.rstrip().endswith(")"))

    def test_deny_fixtures_exit_two_with_one_line(self):
        names = sorted(os.listdir(os.path.join(FX, "deny")))
        self.assertEqual(len(names), 59)
        codes = set()
        for name in names:
            with self.subTest(name=name):
                rc, out, err = gate(paths("deny", name))
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertRegex(err, r"^DENY [a-z_]+: [^\n]+\n$")
                code = err.split(":")[0].split(" ")[1]
                self.assertEqual(code, name.split("__")[0])
                codes.add(code)
        for needed in ("missing_input", "bad_json", "unknown_key"):
            self.assertIn(needed, codes)

    def test_wrong_argument_count(self):
        rc, out, err = gate(["only-one"])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_input: "))

    def test_mismatch_is_not_forced_to_zero(self):
        rc, out, err = gate(plant_args("b_reads_like_a"))
        self.assertEqual(rc, 1)
        self.assertIn("MISMATCH row 4 b: declared PASS, observed FAIL", out)

    def test_row_order_swap_is_a_mismatch(self):
        rc, out, err = gate(plant_args("row_order_swap"))
        self.assertEqual(rc, 1)
        self.assertGreaterEqual(out.count("MISMATCH row"), 2)

    def test_extra_and_missing_rows(self):
        self.assertIn("has no observed row", gate(plant_args("extra_row"))[1])
        self.assertIn("has no declared row", gate(plant_args("missing_row"))[1])

    def test_deterministic_output(self):
        a, b = gate(plant_args()), gate(plant_args())
        self.assertEqual(a, b)

    def test_timeout_denies(self):
        with self.assertRaises(G.Deny) as ctx:
            G.on_alarm(0, None)
        self.assertEqual(ctx.exception.code, "timeout")
        with mock.patch.object(G, "run_gate", side_effect=G.Deny("timeout", "ran long")):
            rc, out, err = gate(plant_args())
        self.assertEqual((rc, out, err), (2, "", "DENY timeout: ran long\n"))

    def test_no_network_and_no_read(self):
        def boom(*a, **k):
            raise AssertionError("network or read used")
        with mock.patch.object(socket, "socket", boom), \
                mock.patch.object(urllib.robotparser.RobotFileParser, "read", boom):
            self.assertEqual(gate(plant_args())[0], 0)
            self.assertEqual(gate(paths("valid", "edges"))[0], 0)


class LoaderTests(unittest.TestCase):
    def deny_of(self, name, data, loader=None):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, name)
            with open(p, "wb") as fh:
                fh.write(data)
            with self.assertRaises(G.Deny) as ctx:
                (loader or G.load_registry)(p)
            return ctx.exception.code

    def test_missing_file(self):
        with self.assertRaises(G.Deny) as ctx:
            G.load_json(os.path.join(FX, "nope.json"))
        self.assertEqual(ctx.exception.code, "missing_input")

    def test_not_json_and_bad_constants(self):
        self.assertEqual(self.deny_of("a.json", b"{"), "bad_json")
        self.assertEqual(self.deny_of("a.json", b'{"a": NaN}'), "bad_json")
        self.assertEqual(self.deny_of("a.json", b'{"a": 1, "a": 2}'), "bad_json")
        self.assertEqual(self.deny_of("a.json", b"\xff"), "bad_json")

    def test_float_is_rejected(self):
        self.assertEqual(self.deny_of("a.json", b'{"a": 1.5}'), "bad_type")

    def test_head_rules(self):
        head = {"label": "SYNTHETIC", "TIMEOUT": {"seconds": 300, "on_expiry": "DENY"}, "providers": []}
        for edit, code in ((lambda h: h.update(label="x"), "bad_value"),
                           (lambda h: h["TIMEOUT"].update(on_expiry="PASS"), "bad_timeout"),
                           (lambda h: h["TIMEOUT"].update(seconds=299), "bad_timeout"),
                           (lambda h: h.update(extra=1), "unknown_key"),
                           (lambda h: h.pop("TIMEOUT"), "missing_key"),
                           (lambda h: h.update(providers=[]), "bad_value")):
            h = json.loads(json.dumps(head))
            edit(h)
            self.assertEqual(self.deny_of("r.json", json.dumps(h).encode()), code)

    def test_bool_is_not_an_integer(self):
        with self.assertRaises(G.Deny):
            G.check_int(True, "x")
        with self.assertRaises(G.Deny):
            G.check_int(-1, "x")
        self.assertEqual(G.check_int(0, "x"), 0)

    def test_detail_is_one_line(self):
        self.assertEqual(G.Deny("c", "a\nb  c").detail, "a b c")

    def test_all_valid_and_mismatch_files_are_labelled(self):
        for root in ("valid", "mismatch"):
            for dirpath, _, files in os.walk(os.path.join(FX, root)):
                for f in files:
                    with open(os.path.join(dirpath, f), encoding="utf-8") as fh:
                        doc = json.load(fh)
                    self.assertEqual(doc["label"], "SYNTHETIC", os.path.join(dirpath, f))

    def test_fixture_readme_has_the_label(self):
        with open(os.path.join(FX, "README.md"), encoding="utf-8") as fh:
            self.assertIn("SYNTHETIC", fh.read())


class MutantRunnerTests(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        v = mutants.classify(None, "", True, "m")
        self.assertEqual(v, "TIMEOUT")
        self.assertFalse(mutants.is_killed(v))

    def test_crash_is_not_a_kill(self):
        for rc, out in ((mutants.LOAD_FAILED, ""), (0, "no probe\n"), (0, "PROBE_LOADED m\nnot json\n"),
                        (0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n'), (0, None)):
            v = mutants.classify(rc, out, False, "m")
            self.assertEqual(v, "CRASH", (rc, out))
            self.assertFalse(mutants.is_killed(v))

    def test_kill_needs_a_behaviour_failure(self):
        self.assertTrue(mutants.is_killed(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m")))
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")

    def test_probe_must_name_this_mutant(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED other\n{"failures": 1, "errors": 0}\n', False, "m"), "CRASH")

    def test_tally(self):
        c = mutants.tally(["KILLED-behaviour", "CRASH", "TIMEOUT", "SURVIVED", "KILLED-behaviour"])
        self.assertEqual(c, {"KILLED-behaviour": 2, "CRASH": 1, "TIMEOUT": 1, "SURVIVED": 1})

    def test_mutant_timeout_declares_deny(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_required_mutants_present(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for r in mutants.REQUIRED:
            self.assertIn(r, names)
        self.assertGreaterEqual(len(mutants.REQUIRED), 8)


if __name__ == "__main__":
    unittest.main()
