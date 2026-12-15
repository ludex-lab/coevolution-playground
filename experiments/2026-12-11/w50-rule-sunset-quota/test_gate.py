"""Gate tests: fixtures, DENY hardening, caps, ties, exact mapping, hygiene."""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rulebook_gate as gate  # noqa: E402

FX_DIR = os.path.join(HERE, "fixtures")
DENY_DIR = os.path.join(FX_DIR, "deny")
NAMES = ("case.json", "rules.json", "events.json")
ISOLATING = {
    "healthy": [], "healthy_empty_book": [], "quota_breach": ["quota_breach"],
    "book_over_cap": ["book_over_cap"], "zombie_hold": ["zombie_rule"],
    "zombie_escalate": ["zombie_rule"], "late_renew_is_not_revival": ["zombie_rule"],
    "retired_apply": ["zombie_rule"], "conflict": ["conflict"],
    "creation_spike": ["creation_spike"], "cost_short": ["cost_short"],
    "budget_breach": ["budget_breach"], "unmeasured": ["unmeasured"],
}


def cli(paths):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-B", os.path.join(HERE, "rulebook_gate.py")] + list(paths),
                       capture_output=True, timeout=60, env=env)
    return p.returncode, p.stdout, p.stderr


def fixture_paths(d):
    return [os.path.join(d, n) for n in NAMES]


def load_docs(d):
    docs = []
    for n in NAMES:
        with open(os.path.join(d, n), encoding="utf-8") as fh:
            docs.append(json.load(fh))
    return docs


def expect(d):
    with open(os.path.join(d, "expect.json"), encoding="utf-8") as fh:
        return json.load(fh)


def codes_of(text):
    return sorted({ln.split(" code=")[1].split(" ")[0] for ln in text.splitlines() if ln.startswith("FINDING ")})


def metrics(text):
    line = [ln for ln in text.splitlines() if ln.startswith("METRICS ")]
    assert len(line) == 1
    return dict(part.split("=", 1) for part in line[0].split()[1:])


def base_case(**kw):
    c = {"agents": ["a1", "a2", "a3"], "days": 20, "as_of_day": 12, "sunset_days": 7,
         "quota_per_agent": 3, "book_cap": 8, "window_days": 5, "max_creates_per_agent": 3,
         "create_cost_actions": 3, "renew_cost_actions": 1, "actions_per_agent_day": 9,
         "on_zombie": "HOLD", "on_unmeasured": "HOLD"}
    c.update(kw)
    return c


def assert_one_deny_line(tc, code, out, err, want):
    tc.assertEqual(code, 2)
    tc.assertEqual(out, b"")
    tc.assertTrue(err.endswith(b"\n"))
    tc.assertEqual(err.count(b"\n"), 1)
    tc.assertNotIn(b"\r", err)
    tc.assertTrue(err.startswith(("DENY %s: " % want).encode()), err)


class TestFixtures(unittest.TestCase):
    def test_isolating_fixtures_exact_code_set_and_exit(self):
        for name, codes in ISOLATING.items():
            d = os.path.join(FX_DIR, name)
            code, out, err = cli(fixture_paths(d))
            self.assertEqual(expect(d), {"exit": 0 if not codes else 1, "codes": codes}, name)
            self.assertEqual(code, 0 if not codes else 1, name)
            self.assertEqual(err, b"", name)
            self.assertEqual(codes_of(out.decode()), codes, name)

    def test_each_finding_code_reachable_alone(self):
        alone = {c[0] for c in ISOLATING.values() if len(c) == 1}
        self.assertEqual(alone, set(gate.FINDING_CODES))

    def test_fixture_folders_all_listed(self):
        self.assertEqual(sorted(n for n in os.listdir(FX_DIR) if n != "deny"),
                         sorted(list(ISOLATING) + ["boundary_caps"]))

    def test_verdict_line_and_exit_mapping(self):
        for name in ISOLATING:
            d = os.path.join(FX_DIR, name)
            code, out, err = cli(fixture_paths(d))
            lines = out.decode().splitlines()
            findings = [ln for ln in lines if ln.startswith("FINDING ")]
            self.assertEqual(lines[:len(findings)], findings)
            self.assertTrue(lines[-2].startswith("METRICS "))
            if not findings:
                self.assertEqual(lines[-1], "HEALTHY findings=0")
                continue
            sev = {ln.split(" severity=")[1].split(" ")[0] for ln in findings}
            top = "ESCALATE" if "ESCALATE" in sev else "HOLD"
            first = findings[0].split(" code=")[1].split(" ")[0]
            self.assertEqual(lines[-1], "%s %s findings=%d" % (top, first, len(findings)))

    def test_exact_lines_healthy(self):
        code, out, err = cli(fixture_paths(os.path.join(FX_DIR, "healthy")))
        self.assertEqual(out.decode(),
                         "METRICS day0_live=3 as_of_live=5 creates=6 retires=1 expiries=3 net_growth=2/3 "
                         "net_growth_pct=66.7% retire_create_ratio=1/6 rule_day_evals=97\nHEALTHY findings=0\n")

    def test_exact_finding_key_value_mapping(self):
        want = {
            "quota_breach": "FINDING day=8 seq=4 severity=ESCALATE code=quota_breach agent=a2 owned=4 quota=3 diff=1",
            "book_over_cap": "FINDING day=1 seq=1 severity=ESCALATE code=book_over_cap live=9 cap=8 diff=1",
            "conflict": "FINDING day=2 seq=2 severity=ESCALATE code=conflict r1=n1 r2=n2 scope=dock key=lift",
            "creation_spike": "FINDING day=7 seq=5 severity=ESCALATE code=creation_spike agent=a3 count=4 limit=3 diff=1 window=5",
            "cost_short": "FINDING day=2 seq=1 severity=ESCALATE code=cost_short agent=a1 op=create rule=n1 spent=1 cost=3 shortfall=2",
            "budget_breach": "FINDING day=3 seq=3 severity=ESCALATE code=budget_breach agent=a2 total=11 limit=9 excess=2",
            "unmeasured": "FINDING day=2 seq=1 severity=HOLD code=unmeasured agent=a1 op=create rule=n1",
            "zombie_hold": "FINDING day=10 seq=1 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=expired",
            "zombie_escalate": "FINDING day=10 seq=1 severity=ESCALATE code=zombie_rule agent=a2 op=apply rule=r1 state=expired",
            "retired_apply": "FINDING day=3 seq=2 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=retired",
        }
        for name, line in want.items():
            code, out, err = cli(fixture_paths(os.path.join(FX_DIR, name)))
            findings = [ln for ln in out.decode().splitlines() if ln.startswith("FINDING ")]
            self.assertEqual(findings, [line], name)

    def test_late_renew_is_not_revival_two_zombies(self):
        code, out, err = cli(fixture_paths(os.path.join(FX_DIR, "late_renew_is_not_revival")))
        lines = out.decode().splitlines()
        self.assertEqual(lines[0], "FINDING day=10 seq=1 severity=HOLD code=zombie_rule agent=a1 op=renew rule=r1 state=expired")
        self.assertEqual(lines[1], "FINDING day=11 seq=2 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=expired")
        self.assertEqual(lines[-1], "HOLD zombie_rule findings=2")

    def test_empty_book_metrics_na(self):
        code, out, err = cli(fixture_paths(os.path.join(FX_DIR, "healthy_empty_book")))
        m = metrics(out.decode())
        self.assertEqual((m["net_growth"], m["net_growth_pct"], m["retire_create_ratio"]), ("n/a", "n/a", "n/a"))
        self.assertEqual(code, 0)

    def test_cost_bound_every_fixture(self):
        for name in sorted(n for n in os.listdir(FX_DIR) if n != "deny"):
            d = os.path.join(FX_DIR, name)
            case, rules, events = load_docs(d)
            code, out, err = gate.run_objects(case, rules, events)
            creates = sum(1 for e in events["events"] if e["op"] == "create")
            n_rules = len(rules["rules"]) + creates
            bound = max(1, n_rules) * (len(events["events"]) + 2) * 4
            self.assertLessEqual(int(metrics(out)["rule_day_evals"]), bound, name)

    def test_determinism_two_runs(self):
        for name in ("healthy", "boundary_caps", "late_renew_is_not_revival"):
            p = fixture_paths(os.path.join(FX_DIR, name))
            self.assertEqual(cli(p), cli(p))


class TestBoundaryCaps(unittest.TestCase):
    def test_boundary_fixture_at_every_cap(self):
        d = os.path.join(FX_DIR, "boundary_caps")
        case, rules, events = load_docs(d)
        creates = sum(1 for e in events["events"] if e["op"] == "create")
        self.assertEqual(len(case["agents"]), gate.MAX_AGENTS)
        self.assertEqual(case["days"], gate.MAX_DAYS)
        self.assertEqual(len(rules["rules"]) + creates, gate.MAX_RULES)
        self.assertEqual(len(events["events"]), gate.MAX_EVENTS)
        self.assertEqual(os.path.getsize(os.path.join(d, "events.json")), 65536)
        code, out, err = cli(fixture_paths(d))
        self.assertEqual((code, err), (0, b""))

    def test_oversize_fixture_is_cap_plus_one(self):
        d = os.path.join(DENY_DIR, "oversized")
        self.assertEqual(os.path.getsize(os.path.join(d, "events.json")), 65537)
        code, out, err = cli(fixture_paths(d))
        assert_one_deny_line(self, code, out, err, "oversized")

    def test_exact_cap_vs_cap_plus_one_each_role(self):
        docs = {"case.json": base_case(), "rules.json": {"rules": []}, "events.json": {"events": []}}
        for role in NAMES:
            with tempfile.TemporaryDirectory() as tmp:
                for size, want in ((65536, None), (65537, "oversized")):
                    for n, obj in docs.items():
                        data = (json.dumps(obj) + "\n").encode()
                        if n == role:
                            data = data[:-1] + b" " * (size - len(data)) + b"\n"
                            self.assertEqual(len(data), size)
                        with open(os.path.join(tmp, n), "wb") as fh:
                            fh.write(data)
                    code, out, err = cli([os.path.join(tmp, n) for n in NAMES])
                    if want is None:
                        self.assertEqual((code, err), (0, b""), role)
                    else:
                        assert_one_deny_line(self, code, out, err, want)

    def test_caps_plus_one_fixtures(self):
        for name in ("agents_over_cap", "agents_empty", "days_over_cap", "days_zero", "rules_over_cap",
                     "rules_total_over_cap", "events_over_cap"):
            code, out, err = cli(fixture_paths(os.path.join(DENY_DIR, name)))
            assert_one_deny_line(self, code, out, err, "bad_value")


class TestDeny(unittest.TestCase):
    def test_every_deny_fixture_one_line(self):
        seen = set()
        for name in sorted(os.listdir(DENY_DIR)):
            d = os.path.join(DENY_DIR, name)
            want = expect(d)["deny"]
            self.assertIn(want, gate.DENY_CODES)
            seen.add(want)
            code, out, err = cli(fixture_paths(d))
            assert_one_deny_line(self, code, out, err, want)
        self.assertEqual(seen, set(gate.DENY_CODES))
        self.assertEqual(len(gate.DENY_CODES), 18)

    def test_one_fixture_named_for_each_code(self):
        names = set(os.listdir(DENY_DIR))
        for c in gate.DENY_CODES:
            self.assertIn(c, names)
            self.assertEqual(expect(os.path.join(DENY_DIR, c))["deny"], c)

    def test_gate_source_uses_only_closed_codes(self):
        with open(os.path.join(HERE, "rulebook_gate.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        used = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Deny":
                used.add(node.args[0].value)
        self.assertTrue(used <= set(gate.DENY_CODES))
        self.assertIn("DENY missing_file:", open(os.path.join(HERE, "rulebook_gate.py"), encoding="utf-8").read())

    def test_deep_nesting_maps_to_bad_json_each_role(self):
        with self.assertRaises(RecursionError):
            json.loads("[" * 30000)
        good = {"case.json": json.dumps(base_case()), "rules.json": '{"rules": []}', "events.json": '{"events": []}'}
        for role in NAMES:
            for deep in ("[" * 30000, '{"a":' * 12000, "[" * 30000 + "]" * 30000):
                with tempfile.TemporaryDirectory() as tmp:
                    for n in NAMES:
                        with open(os.path.join(tmp, n), "w", encoding="utf-8") as fh:
                            fh.write(deep if n == role else good[n])
                    self.assertLess(os.path.getsize(os.path.join(tmp, role)), 65537)
                    code, out, err = cli([os.path.join(tmp, n) for n in NAMES])
                    assert_one_deny_line(self, code, out, err, "bad_json")

    def test_newline_and_cr_in_path_stay_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            odd = os.path.join(tmp, "p\nq\rr\tz")
            os.mkdir(odd)
            for n in NAMES:
                with open(os.path.join(odd, n), "w", encoding="utf-8") as fh:
                    fh.write("{")
            code, out, err = cli([os.path.join(odd, n) for n in NAMES])
            assert_one_deny_line(self, code, out, err, "bad_json")
            code, out, err = cli([os.path.join(odd, "absent\n.json")] + [os.path.join(odd, n) for n in NAMES[1:]])
            assert_one_deny_line(self, code, out, err, "missing_file")
            self.assertIn(b"p\\nq\\rr\\tz", err)
            self.assertIn(b"absent\\n.json", err)

    def test_wrong_arg_count_is_one_line(self):
        code, out, err = cli([])
        assert_one_deny_line(self, code, out, err, "missing_file")

    def test_escape_function(self):
        self.assertEqual(gate.esc("a\nb\rc\td\\e\x00f\u2028g\U0001F600"),
                         "a\\nb\\rc\\td\\\\e\\x00f\\u2028g\U0001F600")
        self.assertEqual(gate.esc("\ud800"), "\\ud800")

    def test_newline_in_id_fixture_escaped(self):
        code, out, err = cli(fixture_paths(os.path.join(DENY_DIR, "newline_in_id")))
        assert_one_deny_line(self, code, out, err, "duplicate_rule_id")
        self.assertIn(b"r\\n1", err)


class TestTiesAndOrder(unittest.TestCase):
    def run_lines(self, case, rules, events):
        code, out, err = gate.run_objects(case, {"rules": rules}, {"events": events})
        self.assertEqual(err, "")
        return code, out.splitlines()

    def test_newline_ids_on_stdout_stay_one_line_each(self):
        rules = [{"id": "x\ny", "owner": "a1", "scope": "s\r", "key": "k\t", "directive": "require", "created_day": 0},
                 {"id": "x\nz", "owner": "a1", "scope": "s\r", "key": "k\t", "directive": "forbid", "created_day": 0}]
        code, lines = self.run_lines(base_case(), rules, [{"day": 1, "seq": 0, "agent": "a1", "op": "apply",
                                                           "rule_id": "x\ny", "actions_spent": 0}])
        self.assertEqual(lines[0], "FINDING day=1 seq=0 severity=ESCALATE code=conflict r1=x\\ny r2=x\\nz scope=s\\r key=k\\t")
        self.assertEqual(len(lines), 3)

    def test_quota_ties_sorted_by_agent(self):
        rules = [{"id": "q%d%s" % (i, a), "owner": a, "scope": "s", "key": "k%d%s" % (i, a),
                  "directive": "require", "created_day": 0} for a in ("a3", "a1") for i in range(2)]
        code, lines = self.run_lines(base_case(quota_per_agent=1, book_cap=64), rules,
                                     [{"day": 1, "seq": 5, "agent": "a2", "op": "apply", "rule_id": "q0a3", "actions_spent": 0}])
        self.assertEqual(lines[:2], [
            "FINDING day=1 seq=5 severity=ESCALATE code=quota_breach agent=a1 owned=2 quota=1 diff=1",
            "FINDING day=1 seq=5 severity=ESCALATE code=quota_breach agent=a3 owned=2 quota=1 diff=1"])
        self.assertEqual(lines[-1], "ESCALATE quota_breach findings=2")

    def test_conflict_last_pair_and_pair_order(self):
        ids = ["r1", "r2", "r3", "r4", "r5"]
        dirs = ["require", "set:a", "set:a", "set:b", "set:c"]
        rules = [{"id": i, "owner": "a1", "scope": "s", "key": "k" if n >= 3 else "k%d" % n,
                  "directive": dv, "created_day": 0} for n, (i, dv) in enumerate(zip(ids, dirs))]
        code, lines = self.run_lines(base_case(quota_per_agent=9), rules,
                                     [{"day": 0, "seq": 0, "agent": "a1", "op": "apply", "rule_id": "r1", "actions_spent": 0}])
        self.assertEqual(lines[0], "FINDING day=0 seq=0 severity=ESCALATE code=conflict r1=r4 r2=r5 scope=s key=k")
        self.assertEqual(len(lines), 3)
        rules = [{"id": i, "owner": "a1", "scope": "s", "key": "k", "directive": dv, "created_day": 0}
                 for i, dv in (("d", "forbid"), ("a", "require"), ("c", "require"), ("b", "set:x"))]
        code, lines = self.run_lines(base_case(quota_per_agent=9), rules,
                                     [{"day": 0, "seq": 0, "agent": "a1", "op": "apply", "rule_id": "a", "actions_spent": 0}])
        pairs = [ln.split(" code=conflict ")[1] for ln in lines if " code=conflict " in ln]
        self.assertEqual(pairs, ["r1=a r2=d scope=s key=k", "r1=c r2=d scope=s key=k"])

    def test_verdict_names_first_sorted_code_not_worst(self):
        case = base_case()
        events = [{"day": 1, "seq": 1, "agent": "a1", "op": "create", "rule_id": "n1",
                   "scope": "s", "key": "k", "directive": "require"},
                  {"day": 1, "seq": 2, "agent": "a1", "op": "create", "rule_id": "n2",
                   "scope": "s", "key": "j", "directive": "require", "actions_spent": 1}]
        code, lines = self.run_lines(case, [], events)
        self.assertEqual(lines[-1], "ESCALATE unmeasured findings=2")
        self.assertEqual(code, 1)

    def test_same_day_retire_then_apply_is_zombie(self):
        rules = [{"id": "r1", "owner": "a1", "scope": "s", "key": "k", "directive": "require", "created_day": 0}]
        events = [{"day": 2, "seq": 7, "agent": "a1", "op": "retire", "rule_id": "r1", "actions_spent": 0},
                  {"day": 2, "seq": 8, "agent": "a2", "op": "apply", "rule_id": "r1", "actions_spent": 0}]
        code, lines = self.run_lines(base_case(), rules, events)
        self.assertEqual(lines[0], "FINDING day=2 seq=8 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=retired")

    def test_sunset_boundary_day(self):
        rules = [{"id": "r1", "owner": "a1", "scope": "s", "key": "k", "directive": "require", "created_day": 0}]
        for day, n in ((7, 0), (8, 1)):
            code, lines = self.run_lines(base_case(), rules, [{"day": day, "seq": 0, "agent": "a2", "op": "apply",
                                                               "rule_id": "r1", "actions_spent": 0}])
            self.assertEqual(sum(1 for ln in lines if ln.startswith("FINDING ")), n, day)

    def test_growth_pct_rounding_half_away_from_zero(self):
        self.assertEqual(gate._pct(1, 8), "12.5%")
        self.assertEqual(gate._pct(1, 16), "6.3%")
        self.assertEqual(gate._pct(-1, 16), "-6.3%")
        self.assertEqual(gate._pct(-1, 3000), "0.0%")
        self.assertEqual(gate._pct(2, 3), "66.7%")


class TestDeclared(unittest.TestCase):
    def test_timeout_declared_in_code_and_readme(self):
        self.assertEqual(gate.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})
        with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn('TIMEOUT={"seconds":60,"on_expiry":"DENY"}', text)
        self.assertIn("no timer enforces it", text)

    def test_demo_matches_transcript(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        runs = [subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")], capture_output=True,
                               env=env, timeout=60).stdout for _ in range(2)]
        with open(os.path.join(HERE, "transcript.md"), "rb") as fh:
            pinned = fh.read()
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(runs[0], pinned)


# ---------------------------------------------------------------- hygiene
# sha256 of the lowercase banned stems; no stem is spelled out in this repo.
BANNED_SHA256 = {
    "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9": 5,
    "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f": 4,
    "74e21680eac7385ca408cb01878465fd693b37e58eb0c0c32663a2d8f15d8136": 7,
    "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c": 6,
    "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9": 10,
    "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd": 5,
    "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f": 7,
    "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9": 3,
    "c52ddf65534b7b46035084358ab7902be4bfef220bdb503ac7039cc861905b05": 10,
    "e9671acd244849c57167c658fa2f969752048f7ab184a3dcf5c46cb4d56ae124": 4,
    "2cc974af6afc822c42a4e914df05c697348b80420941f6b27561b2bf688587b7": 5,
    "c50ae74cbe61b2124a4b27fff3a4ca2c6e90530907d4939ddd467fbe2ab0f5b8": 12,
    "d70b8e28e0ce87164f95f8144e86fc9f3bb2ceb1b8c8f765683ab95f70ffd867": 4,
    "d3ac25ddc7ba9779c0556d543e4994d158e16a5a359347a1321dd236f1af0b67": 4,
}
# Case-sensitive uppercase token (3 letters).
UPPER_SHA256 = {"74b313a5c9bcb2a8b02b5695881c3990362690cef6b8e8f3fbd7c957a40922b3": 3}
# Prose words to avoid in fixtures and codes.
PROSE_SHA256 = {
    "fe14010b4fe83303852f0467c919ef9a7ca089b91e96e3aad7d426dd87079297": 6,
    "4a3cdfae6f291c8f544daea5b72905cf9e74c1ed427d831ad0d7ca00c73c794d": 6,
    "268ad70eb5bc4737a2ae28162cbca30118cc94520e49ef1ac5f72c85d3f2caa9": 4,
}


def hits(text, table):
    found = []
    for length in sorted(set(table.values())):
        windows = {text[i:i + length] for i in range(len(text) - length + 1)}
        for w in windows:
            if hashlib.sha256(w.encode("utf-8", "surrogatepass")).hexdigest() in table:
                found.append(w)
    return found


def repo_files():
    out = []
    for dp, dn, fn in os.walk(HERE):
        dn.sort()
        for n in sorted(fn):
            out.append(os.path.join(dp, n))
    day_readme = os.path.join(os.path.dirname(HERE), "README.md")
    if os.path.exists(day_readme):
        out.append(day_readme)
    return out


def folded_strings(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value
        elif isinstance(node, ast.JoinedStr):
            yield "".join(v.value for v in node.values if isinstance(v, ast.Constant))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            parts = [node.left, node.right]
            if all(isinstance(p, ast.Constant) and isinstance(p.value, str) for p in parts):
                yield parts[0].value + parts[1].value


class TestHygiene(unittest.TestCase):
    def test_no_bytecode(self):
        for dp, dn, fn in os.walk(HERE):
            self.assertNotIn("__pycache__", dn)
            self.assertFalse([n for n in fn if n.endswith(".pyc")])

    def test_banned_stems_contents_names_fragments(self):
        for path in repo_files():
            rel = os.path.relpath(path, HERE)
            with open(path, "rb") as fh:
                raw = fh.read().decode("utf-8", "replace")
            low = raw.lower()
            self.assertEqual(hits(low, BANNED_SHA256), [], rel)
            self.assertEqual(hits(re.sub(r"[^a-z]", "", low), BANNED_SHA256), [], rel + " (letters only)")
            self.assertEqual(hits(raw, UPPER_SHA256), [], rel)
            self.assertEqual(hits(rel.lower(), BANNED_SHA256), [], rel + " (name)")

    def test_banned_stems_in_ast_strings(self):
        for path in repo_files():
            if path.endswith(".py"):
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                for s in folded_strings(tree):
                    self.assertEqual(hits(s.lower(), BANNED_SHA256), [], path)

    def test_prose_words_absent_from_fixtures_and_codes(self):
        for path in repo_files():
            if os.sep + "fixtures" + os.sep in path:
                with open(path, "rb") as fh:
                    low = fh.read().decode("utf-8", "replace").lower()
                self.assertEqual(hits(low, PROSE_SHA256), [], path)
        for c in gate.DENY_CODES + gate.FINDING_CODES:
            self.assertEqual(hits(c, PROSE_SHA256), [], c)

    def test_no_conflict_markers(self):
        marker = re.compile(r"^(<{7}|={7}|>{7})( |$)", re.M)
        for path in repo_files():
            with open(path, "rb") as fh:
                self.assertIsNone(marker.search(fh.read().decode("utf-8", "replace")), path)

    def test_stdlib_imports_only(self):
        local = {"rulebook_gate", "oracle", "streams", "mutants", "mutant_probe", "demo", "test_gate", "test_oracle"}
        stdlib = set(sys.stdlib_module_names)
        for path in repo_files():
            if path.endswith(".py"):
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                for node in ast.walk(tree):
                    names = []
                    if isinstance(node, ast.Import):
                        names = [a.name.split(".")[0] for a in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        names = [node.module.split(".")[0]]
                    for n in names:
                        self.assertTrue(n in stdlib or n in local, (path, n))
                        self.assertNotIn(n, ("sqlite3", "socket", "http", "urllib", "ssl"))

    def test_day_readme_shape(self):
        path = os.path.join(os.path.dirname(HERE), "README.md")
        if not os.path.exists(path):
            self.skipTest("day README not beside this folder")
        with open(path, "rb") as fh:
            data = fh.read()
        self.assertTrue(data.endswith(b".\n") and not data.endswith(b"\n\n"))
        lines = data.decode("utf-8").split("\n")
        footer = "Do not merge experiment PRs without Ork review."
        self.assertEqual(lines[-2], footer)
        self.assertEqual(sum(1 for ln in lines if ln == footer), 1)
        bullets = [ln for ln in lines if ln.startswith("- [")]
        self.assertEqual(len(bullets), 2)
        self.assertTrue(bullets[0].startswith("- [w49-phone-trace-fairness](w49-phone-trace-fairness/): "))
        self.assertTrue(bullets[1].startswith("- [w50-rule-sunset-quota](w50-rule-sunset-quota/): "))


if __name__ == "__main__":
    unittest.main()
