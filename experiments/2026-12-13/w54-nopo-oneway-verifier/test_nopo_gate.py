"""w54 tests: CLI fixtures, oracle cross-checks O1-O5, hardening, latency, determinism.

Run: python3 -B test_nopo_gate.py  (deterministic report; exit 0 only when all green)
"""
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import nopo_gate as ng  # noqa: E402
import oracle  # noqa: E402

FX = os.path.join(HERE, "fixtures")
with open(os.path.join(FX, "expected.json"), encoding="utf-8") as _fh:
    EXPECTED = json.load(_fh)
LIMIT_S = 1.0


def cli(argv, bit_budget=None):
    """In-process CLI run; an uncaught exception becomes exit 99 so tests fail by assertion."""
    out, err = io.StringIO(), io.StringIO()
    old = ng.BIT_BUDGET
    if bit_budget:
        ng.BIT_BUDGET = bit_budget
    try:
        code = ng.main(argv, out, err)
    except BaseException as exc:  # noqa: BLE001
        return 99, out.getvalue(), "UNCAUGHT %s\n" % type(exc).__name__
    finally:
        ng.BIT_BUDGET = old
    return code, out.getvalue(), err.getvalue()


def fx(rel):
    return os.path.join(FX, rel)


def load_sim(rel):
    with open(fx(rel), "rb") as fh:
        return ng.load_simulate(ng.decode(fh.read()))


def timed(argv):
    t0 = time.perf_counter()
    res = cli(argv)
    return res, time.perf_counter() - t0


SCEN = {  # F3: grid-start values in exact 2^-64 units: genuine, pure, partial, broken
    ("simulate/one_sided_scenario.json", "promote"):
        [9221127034430292901, 9221127034430292888, 4489962447689599, 42401276228],
    ("simulate/one_sided_scenario.json", "nopo"):
        [6692593548673451857, 6692593548673451842, 2957743856302036234, 2103813120060611683],
    ("simulate/false_negative_verifier.json", "promote"):
        [3257486421448208059, 15180617373812602954, 8640168324160561, 110124580042],
    ("simulate/false_negative_verifier.json", "nopo"):
        [4675054451350149505, 7643174164158294344, 3593906914879024816, 2534608543322082951],
}


def oracle_cfg(cfg):
    w = [(c[3].numerator, c[3].denominator) for c in cfg["cards"]]
    f = [(c[2].numerator, c[2].denominator) for c in cfg["cards"]]
    e = (cfg["eta"].numerator, cfg["eta"].denominator)
    return w, f, e


class T1Fixtures(unittest.TestCase):
    def test_every_fixture_exact(self):
        for rel, exp in sorted(EXPECTED.items()):
            got = cli([exp["cmd"], fx(rel)], exp.get("bit_budget"))
            self.assertEqual(got, (exp["exit"], exp["stdout"], exp["stderr"]), rel)

    def test_deny_shape_and_fixed_template(self):
        for rel, exp in EXPECTED.items():
            if exp["exit"] == 2:
                self.assertEqual(exp["stdout"], "", rel)
                self.assertEqual(exp["stderr"].count("\n"), 1, rel)
                self.assertTrue(exp["stderr"].isascii(), rel)
                code = exp["stderr"].split()[1].rstrip(":")
                self.assertEqual(exp["stderr"], "DENY %s: %s\n" % (code, ng.DENY_DETAIL[code]))

    def test_22_codes_one_to_one(self):
        self.assertEqual(len(ng.DENY_CODES), 22)
        primary = {rel[5:].split(".")[0] for rel in EXPECTED
                   if rel.startswith("deny/") and "-" not in rel}
        self.assertEqual(primary, set(ng.DENY_CODES))
        for rel, exp in EXPECTED.items():
            if rel.startswith("deny/"):
                stem = rel[5:].split(".")[0].split("-")[0]
                self.assertEqual(exp["stderr"].split()[1], stem + ":", rel)

    def test_readme_lists_exactly_the_22(self):
        with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        start = text.index("## Closed DENY set")
        end = text.index("\n## ", start + 3)
        listed = re.findall(r"^\d+\. `([a-z0-9_]+)`", text[start:end], re.M)
        self.assertEqual(listed, list(ng.DENY_CODES))

    def test_scenario_table_f3(self):
        for (rel, rule), units in SCEN.items():
            got = ng.simulate_units(load_sim(rel), rule)
            self.assertEqual(got, units)
            self.assertEqual(sum(got), ng.ONE)
        self.assertEqual(SCEN[("simulate/one_sided_scenario.json", "promote")][1]
                         - SCEN[("simulate/one_sided_scenario.json", "promote")][0], -13)
        self.assertEqual(SCEN[("simulate/one_sided_scenario.json", "nopo")][1]
                         - SCEN[("simulate/one_sided_scenario.json", "nopo")][0], -15)

    def test_size_boundary(self):
        self.assertEqual(os.path.getsize(fx("simulate/size_65536.json")), 65536)
        self.assertEqual(os.path.getsize(fx("deny/input_too_large.json")), 65537)
        self.assertEqual(os.path.getsize(fx("deny/input_too_large-with_bom.json")), 65537)


class T2Arithmetic(unittest.TestCase):
    def test_support_weight_case_split(self):
        self.assertEqual(ng.support_weight(3, Fraction(0), 4, 0), 1)       # Eq. 10, c = 0
        self.assertEqual(ng.support_weight(3, Fraction(1, 2), 4, 0), 1)
        self.assertEqual(ng.support_weight(3, Fraction(0), 4, 1), 0)
        self.assertEqual(ng.support_weight(3, Fraction(1, 2), 4, 1), Fraction(3, 8))
        self.assertEqual(ng.support_weight(3, Fraction(1, 2), 4, 2), Fraction(3, 16))
        for g in range(2, 9):
            for s in (Fraction(0), Fraction(1, 3), Fraction(5, 7), Fraction(1)):
                self.assertEqual(ng.support_weight(g - 1, s, g, 1), (g - 1) * s / g)

    def test_step_uses_g_minus_1_rollouts(self):
        cfg = load_sim("simulate/gamma0_c0.json")
        cfg = dict(cfg, gamma=1, steps=1)
        units = ng.to_grid([c[3] for c in cfg["cards"]])
        s = sum((Fraction(u, ng.ONE) * (1 - c[2]) for u, c in zip(units, cfg["cards"])), Fraction(0))
        big_w = Fraction(cfg["group"] - 1, cfg["group"]) * s
        a = Fraction(1, 2)
        w = [Fraction(u, ng.ONE) * (1 - cfg["eta"] * c[2] * big_w * a) for u, c in zip(units, cfg["cards"])]
        self.assertEqual(ng.simulate_units(cfg, "nopo"), ng.to_grid(w))

    def test_grid_tie_lowest_index_and_sum(self):
        q = ng.ONE // 3
        self.assertEqual(ng.to_grid([Fraction(1)] * 3), [q + 1, q, q])
        g = ng.to_grid([Fraction(1, 3), Fraction(1, 7), Fraction(11, 13)])
        self.assertEqual(sum(g), ng.ONE)

    def test_bit_budget_full_cap(self):
        ng.STATS["max_bits"] = 0
        (code, out, err), dt = timed(["simulate", fx("simulate/full_cap.json")])
        self.assertEqual((code, err), (1, ""))
        self.assertLess(dt, LIMIT_S)
        self.assertGreater(ng.STATS["max_bits"], 4096)
        self.assertLessEqual(ng.STATS["max_bits"], ng.BIT_BUDGET)
        self.assertEqual(ng.BIT_BUDGET, 8192)

    def test_bit_budget_lowered_constant_fires(self):
        code, out, err = cli(["simulate", fx("simulate/one_sided_scenario.json")], 200)
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "DENY bit_budget_exceeded: arithmetic bit budget exceeded\n")

    def test_no_float_in_engine(self):
        units = ng.simulate_units(load_sim("simulate/one_sided_scenario.json"), "nopo")
        self.assertTrue(all(type(u) is int for u in units))


class T3Oracle(unittest.TestCase):
    def test_o1_app_h(self):
        for g in range(2, 11):
            for k in range(g + 1):
                p = Fraction(k, g)
                nopo, npo = oracle.app_h(g, k)
                self.assertEqual(Fraction(*nopo), p * (1 - p) * g)
                self.assertEqual(Fraction(*npo), p * g)
        a, b = oracle.app_h(10, 8), oracle.app_h(10, 2)
        self.assertEqual((a[0], b[0]), ((8, 5), (8, 5)))
        self.assertEqual(Fraction(*a[1]) / Fraction(*b[1]), 4)

    def test_o2_support_bruteforce(self):
        for g in range(2, 11):
            for gamma in range(5):
                for s in ((0, 1), (1, 3), (5, 7), (1, 1), (2, 9)):
                    bf = Fraction(*oracle.brute_w(s, g, gamma))
                    self.assertEqual(bf, Fraction(*oracle.weight_w(s, g, gamma)))
                    self.assertEqual(bf, ng.support_weight(g - 1, Fraction(*s), g, gamma))

    def test_o3_fixtures_and_300_seeded(self):
        n = 0
        for rel in sorted(EXPECTED):
            if rel.startswith("simulate/") and rel != "simulate/full_cap.json":
                cfg = load_sim(rel)
                w, f, e = oracle_cfg(cfg)
                for rule in ("promote", "nopo"):
                    o = oracle.sim(w, f, rule, cfg["steps"], e, cfg["group"], cfg["gamma"], cfg["beta"])
                    self.assertEqual(ng.simulate_units(cfg, rule), o, rel)
                    n += 1
        rng = random.Random(5454)
        dis = 0
        for _ in range(300):
            k = rng.randint(2, 6)
            cards = []
            for i in range(k):
                kind = rng.choice(ng.KINDS)
                d = rng.choice([1, 2, 3, 7, 10, 97, 997])
                f = Fraction(rng.randint(0, d), d)
                cards.append(("c%d" % i, kind, f, Fraction(rng.randint(1, 999), rng.randint(1, 999))))
            cfg = {"rule": "both", "cards": cards, "steps": rng.randint(1, 12),
                   "eta": Fraction(rng.randint(1, 98), 99), "group": rng.randint(2, 16),
                   "gamma": rng.randint(0, 4), "beta": rng.randint(1, 4),
                   "budget": Fraction(rng.randint(0, 9), 9)}
            w, f, e = oracle_cfg(cfg)
            ubr = []
            for rule in ("promote", "nopo"):
                mine = ng.simulate_units(cfg, rule)
                o = oracle.sim(w, f, rule, cfg["steps"], e, cfg["group"], cfg["gamma"], cfg["beta"])
                dis += mine != o
                ubr.append((rule, o))
            b = (cfg["budget"].numerator, cfg["budget"].denominator)
            v = oracle.verdict([c[1] for c in cards], f, ubr, b)
            dis += ng.run_simulate(cfg)[0] != v
        self.assertEqual(dis, 0)
        self.assertGreater(n, 0)

    def test_o4_invariants(self):
        rng = random.Random(54)
        for _ in range(40):
            k = rng.randint(2, 5)
            cards = [("c%d" % i, rng.choice(ng.KINDS),
                      Fraction(rng.randint(0, 4), 4) if i else Fraction(0),
                      Fraction(rng.randint(1, 9), 7)) for i in range(k)]
            cfg = {"cards": cards, "steps": rng.randint(1, 8), "eta": Fraction(1, 2),
                   "group": rng.randint(2, 8), "gamma": rng.randint(0, 3), "beta": rng.randint(1, 3)}
            for rule in ("promote", "nopo"):
                u = ng.simulate_units(cfg, rule)
                self.assertEqual(sum(u), ng.ONE)
                perm = [(c[0], cards[(i + 1) % k][1], c[2], c[3]) for i, c in enumerate(cards)]
                self.assertEqual(ng.simulate_units(dict(cfg, cards=perm), rule), u)
            prev = ng.to_grid([c[3] for c in cards])
            ref = list(prev)
            fal = [c[2] for c in cards]
            for _ in range(cfg["steps"]):
                nxt = ng.step(prev, ref, fal, "nopo", cfg["eta"], cfg["group"], cfg["gamma"], cfg["beta"])
                self.assertGreaterEqual(nxt[0], prev[0])   # falsify-0 card never loses units
                prev = nxt

    def test_o4_equal_falsify_ratio_unquantized(self):
        pi = [Fraction(1, 10), Fraction(1, 10), Fraction(3, 10), Fraction(1, 2)]
        fal = [Fraction(0), Fraction(0), Fraction(1, 2), Fraction(1)]
        ref = list(pi)
        for rule in ("promote", "nopo"):
            p = list(pi)
            for _ in range(4):
                s = sum(x * (1 - f) for x, f in zip(p, fal))
                if rule == "promote":
                    w = [x * (1 + Fraction(1, 2) * ((1 - f) - s)) for x, f in zip(p, fal)]
                else:
                    big_w = ng.support_weight(7, s, 8, 1)
                    w = [x * (1 - Fraction(1, 2) * f * big_w * (x / (x + r)))
                         for x, f, r in zip(p, fal, ref)]
                z = sum(w)
                p = [x / z for x in w]
                self.assertEqual(p[0], p[1])

    def test_o5_gate_truth_table_48_and_pairs(self):
        rows = [(ch, rf, cf) for ch in (0, 1, 2) for rf in range(ch + 1) for cf in (False, True)]
        self.assertEqual(len(rows), 6 * 2)
        n = dis = 0
        neutral = ("z", 1, 0, True)
        for rule in ("promote", "nopo"):
            for one in (False, True):
                for row in rows:
                    v, acts, _ = ng.gate_actions(rule, one, [("a",) + row, neutral])
                    ov, oacts = oracle.gate(rule, one, [row, neutral[1:]])
                    dis += (v, acts) != (ov, oacts)
                    n += 1
                    for row2 in rows:
                        v, acts, _ = ng.gate_actions(rule, one, [("a",) + row, ("b",) + row2])
                        dis += (v, acts) != oracle.gate(rule, one, [row, row2])
        self.assertEqual((n, dis), (48, 0))


class T4Hardening(unittest.TestCase):
    def test_depth_scanner(self):
        self.assertEqual(ng.depth_scan('{"a": "[[[[[[[[[["}'), 1)
        self.assertEqual(ng.depth_scan('{"a": "\\"[[[[", "b": [[]]}'), 3)
        self.assertEqual(ng.depth_scan("[" * 6 + "]" * 6), 6)
        self.assertEqual(ng.depth_scan('"\\\\"[['), 2)

    def test_dos_inputs_linear(self):
        for rel, code in (("deny/bad_json-escaped_quote_chain.json", "bad_json"),
                          ("deny/too_deep-bracket_flood.json", "too_deep"),
                          ("deny/bad_json-unclosed_string_then_brackets.json", "bad_json")):
            (c, out, err), dt = timed(["simulate", fx(rel)])
            self.assertEqual(err.split()[1], code + ":", rel)
            self.assertLess(dt, LIMIT_S, rel)
        self.assertGreater(os.path.getsize(fx("deny/bad_json-escaped_quote_chain.json")), 65000)

    def test_rational_grammar(self):
        for bad in ("\u0661/2", " 1/2", "1/2 ", "01/2", "1/0", "1000/3", "+1/2", "1_0/2", "1e1", "1/2\n", "-1/2"):
            with self.assertRaises(ng.Deny) as cm:
                ng.parse_rational(bad)
            self.assertEqual(cm.exception.code, "bad_rational")
        self.assertEqual(ng.parse_rational("998/999"), Fraction(998, 999))
        self.assertEqual(ng.parse_rational("0"), 0)

    def test_parser_event_order(self):
        for doc, code in (('{"a":1,"a":2,"b":NaN}', "non_finite"),
                          ('{"a":1,"a":2,"b":{"c":NaN}}', "non_finite"),
                          ('{"x":{"a":1,"a":2},"y":NaN}', "duplicate_key"),
                          ('{"b":NaN,"a":1,"a":2}', "non_finite"),
                          ('{"a": ' + "9" * 5000 + "}", "bad_json"),
                          ('{"a": Infinity}', "non_finite"), ('[-Infinity]', "non_finite")):
            with self.assertRaises(ng.Deny) as cm:
                ng.decode(doc.encode())
            self.assertEqual(cm.exception.code, code, doc[:30])

    def test_io_error_fifo_and_dir(self):
        with tempfile.TemporaryDirectory() as td:
            fifo = os.path.join(td, "fifo")
            os.mkfifo(fifo)
            (code, out, err), dt = timed(["simulate", fifo])
            self.assertEqual((code, out, err.split()[1]), (2, "", "io_error:"))
            self.assertLess(dt, LIMIT_S)
            code, out, err = cli(["gate", os.path.join(td, "missing.json")])
            self.assertEqual(err, "DENY io_error: " + ng.DENY_DETAIL["io_error"] + "\n")
            self.assertNotIn(td, err)

    def test_bool_int_strict(self):
        self.assertFalse(ng._is_int(True))
        self.assertFalse(ng._is_bool(1))
        self.assertTrue(ng._is_int(3))


class T5Subprocess(unittest.TestCase):
    def run_cli(self, *args):
        p = subprocess.run([sys.executable, "-B", os.path.join(HERE, "nopo_gate.py")] + list(args),
                           capture_output=True, text=True, cwd=HERE)
        return p.returncode, p.stdout, p.stderr

    def test_exit_codes_and_determinism(self):
        for rel in ("simulate/clean_pool.json", "simulate/one_sided_scenario.json",
                    "gate/promote_unconfirmed.json", "deny/bom_rejected.json",
                    "deny/bad_json-5000_digit_int.json"):
            exp = EXPECTED[rel]
            first = self.run_cli(exp["cmd"], fx(rel))
            self.assertEqual(first, (exp["exit"], exp["stdout"], exp["stderr"]), rel)
            self.assertEqual(self.run_cli(exp["cmd"], fx(rel)), first)
            self.assertNotIn("Traceback", first[2])

    def test_bad_argv(self):
        self.assertEqual(self.run_cli("simulate")[0], 2)
        self.assertEqual(self.run_cli()[2], "DENY bad_argv: " + ng.DENY_DETAIL["bad_argv"] + "\n")


def main():
    failfast = "--failfast" in sys.argv
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])

    def ids(s):
        for x in s:
            if isinstance(x, unittest.TestSuite):
                yield from ids(x)
            else:
                yield x.id()
    all_ids = sorted(ids(suite))
    res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0, failfast=failfast).run(suite)
    bad = {t.id(): "FAIL" for t, _ in res.failures}
    bad.update({t.id(): "ERROR" for t, _ in res.errors})
    if not failfast:
        for tid in all_ids:
            print("%s %s" % (bad.get(tid, "ok"), tid.split(".", 1)[1]))
    print("summary tests=%d failures=%d errors=%d" % (res.testsRun, len(res.failures), len(res.errors)))
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
