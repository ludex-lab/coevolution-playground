"""Seeded exact cross-checks: tds.py versus the independent oracle.py (O1-O4) and self-checks."""
import functools
import itertools
import json
import os
import random
import types
import unittest
from fractions import Fraction

import oracle
import tds


def _rd(path, encoding=None, mode="r"):
    with open(path, mode, encoding=encoding) as fh:
        return fh.read()


def _jl(path, encoding="utf-8"):
    return json.loads(_rd(path, encoding=encoding))

HERE = os.path.dirname(os.path.abspath(__file__))


def fields(out):
    lines = out.split("\n")
    d = dict(ln.split("=", 1) for ln in lines[1:-1])
    d["verdict"] = lines[0]
    return d


@functools.lru_cache(maxsize=None)
def o1_cases():
    rng = random.Random(5353)
    out = []
    for _ in range(600):
        k = rng.randrange(1, 5)
        m = rng.randrange(1, 5)
        zs = rng.sample(range(k + 1), rng.randrange(1, k + 2))
        den = rng.randrange(len(zs), 13)
        cuts = sorted(rng.sample(range(1, den), len(zs) - 1))
        ws = [b - a for a, b in zip([0] + cuts, cuts + [den])]
        out.append((m, [(Fraction(z, k), Fraction(w, den)) for z, w in zip(zs, ws)]))
    return tuple(out)


def o1_disagreements(mod, cases):
    bad = 0
    for m, zd in cases:
        doc = {"schema": "w53-snr/1", "m": m, "on_unmeasured": "HOLD",
               "z_dist": [{"z": str(z), "p": str(p)} for z, p in zd]}
        code, out, _ = mod.evaluate("snr", json.dumps(doc).encode())
        f = fields(out)
        o = oracle.o1_snr(m, zd)
        u = lambda v: "undefined" if v is None else str(v)
        exp_reasons = ",".join(sorted(o["reasons"])) or "none"
        if (f["soft_snr"], f["hard_snr"], f["ratio"], f["bound"], f["reasons"]) != (
                u(o["soft_snr"]), u(o["hard_snr"]), u(o["ratio"]), u(o["bound"]), exp_reasons):
            bad += 1
        elif code != (0 if exp_reasons == "none" else 1):
            bad += 1
    return bad


@functools.lru_cache(maxsize=None)
def o2_cases():
    rng = random.Random(5353)
    out = []
    for i in range(1400):
        n = rng.randrange(2, 7)
        m = rng.randrange(1, 5)
        sizes = [rng.randrange(1, 4) for _ in range(m)]
        alpha = rng.randrange(2, 5)
        new = lambda: [[rng.randrange(alpha) for _ in range(s)] for s in sizes]
        if i < 1000:
            outs = [new() for _ in range(n)]
        elif i < 1200:
            a, b = new(), new()
            outs = [a, b, a, b] + [new() for _ in range(n - 4 if n > 4 else 0)]
        else:
            a = new()
            outs = [a] * n
        out.append(tuple(json.dumps(o) for o in outs))
    return tuple(out)


def o2_disagreements(mod, cases, orc=oracle):
    bad = 0
    keys = ("verdict", "reasons", "soft_winner", "hard_winner", "top_class_size", "tie_at_top", "soft_scores", "hard_scores")
    for enc in cases:
        outs = [json.loads(o) for o in enc]
        ids = ["k%d" % (len(outs) - i) for i in range(len(outs))]
        doc = {"schema": "w53-select/1", "on_unmeasured": "HOLD",
               "candidates": [{"id": i, "outputs": o} for i, o in zip(ids, outs)]}
        code, out, _ = mod.evaluate("select", json.dumps(doc).encode())
        f = fields(out)
        o = orc.o2_select(ids, outs)
        if any(f[k] != o[k] for k in keys) or code != (0 if o["verdict"] == "HEALTHY" else 1):
            bad += 1
    return bad


def o2_census():
    c = {"equal_class_ties": 0, "unequal_suite_sizes": 0, "all_identical": 0}
    for enc in o2_cases():
        outs = [json.loads(o) for o in enc]
        if len({json.dumps(o) for o in outs}) == 1:
            c["all_identical"] += 1
        if len({len(s) for s in outs[0]}) > 1:
            c["unequal_suite_sizes"] += 1
        sizes = {}
        for o in enc:
            sizes[o] = sizes.get(o, 0) + 1
        v = sorted(sizes.values(), reverse=True)
        if len(v) > 1 and v[0] == v[1]:
            c["equal_class_ties"] += 1
    return c


def o3_table():
    rng = random.Random(5353)
    rows = []
    for mu in (Fraction(1, 5), Fraction(1, 2), Fraction(4, 5)):
        for m in (2, 3, 4):
            soft, hard = [], []
            for _ in range(4000):
                draws = [1 if rng.random() < mu else 0 for _ in range(m)]
                soft.append(Fraction(sum(draws), m))
                hard.append(1 if all(draws) else 0)
            def snr(xs):
                e = sum(xs, Fraction(0)) / len(xs)
                v = sum(((x - e) ** 2 for x in xs), Fraction(0)) / len(xs)
                return e * e / v if v else None
            s, h = snr(soft), snr(hard)
            exact = (m * mu / (1 - mu)) / (mu ** m / (1 - mu ** m))
            rows.append((mu, m, None if s is None or h is None else s / h, exact))
    return rows


def o4_failures():
    bad = 0
    for q in ([Fraction(1, 2)] * 2, [Fraction(3, 4), Fraction(1, 4)], [Fraction(1, 3)] * 3,
              [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6)]):
        coll = sum(x * x for x in q)
        for w in (2, 3, 4):
            e = Fraction(0)
            for draw in itertools.product(range(len(q)), repeat=w):
                pr = Fraction(1)
                for i in draw:
                    pr *= q[i]
                doc = {"schema": "w53-ambiguity/1", "threshold": "1/2", "converged": True, "on_unmeasured": "HOLD",
                       "window": [{"id": "w%d" % j, "outputs": [[c]]} for j, c in enumerate(draw)]}
                e += pr * Fraction(fields(tds.evaluate("ambiguity", json.dumps(doc).encode())[1])["delta_hat"])
            bad += e != 1 - coll
    return bad


def broken_oracle():
    src = _rd(os.path.join(HERE, "oracle.py"), encoding="utf-8")
    old = "return Fraction(sum(1 for x, y in zip(sa, sb) if x == y), len(sa))"
    assert src.count(old) == 1
    mod = types.ModuleType("oracle_broken")
    exec(compile(src.replace(old, "return Fraction(sum(1 for x, y in zip(sa, sb) if x == y), 3)"), "oracle_broken", "exec"), mod.__dict__)
    return mod


class CrossChecks(unittest.TestCase):
    def test_o1_snr_600(self):
        self.assertEqual(len(o1_cases()), 600)
        self.assertEqual(o1_disagreements(tds, o1_cases()), 0)

    def test_o2_selector_1400(self):
        self.assertEqual(len(o2_cases()), 1400)
        self.assertEqual(o2_disagreements(tds, o2_cases()), 0)
        c = o2_census()
        self.assertGreaterEqual(min(c.values()), 100)

    def test_o3_empirical_ratio_exceeds_m_squared(self):
        for mu, m, emp, exact in o3_table():
            self.assertGreater(exact, m * m)
            if emp is not None:
                self.assertGreater(emp, m * m)

    def test_o4_collision_expectation(self):
        self.assertEqual(o4_failures(), 0)


class SelfChecks(unittest.TestCase):
    def test_break_oracle_alone(self):
        self.assertGreater(o2_disagreements(tds, o2_cases()[:300], broken_oracle()), 0)

    def test_break_gate_alone(self):
        import mutants
        mod = mutants.load(dict(mutants.MUTANTS)["pooled_mean"])
        self.assertGreater(o2_disagreements(mod, o2_cases()[:300]), 0)

    def test_absent_anchor_is_runner_error(self):
        import mutants
        self.assertEqual(mutants.classify([("no such anchor text", "x")]), "RUNNER_ERROR")


if __name__ == "__main__":
    unittest.main()
