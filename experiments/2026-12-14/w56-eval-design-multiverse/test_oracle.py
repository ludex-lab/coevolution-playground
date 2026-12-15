"""Independent integer oracle: 600 seeded documents, byte-equal on all 14 lines; invariants (F13)."""
import json, random, unittest
from fractions import Fraction
from w56_common import QUICK
import proto
import oracle

DOCS = 600


def gen(rng):
    na, nb = rng.randint(1, 6), rng.randint(1, 6)
    fm = ["f%d" % i for i in range(1, rng.randint(1, 3) + 1)]
    arms = ["a"] * na + ["b"] * nb
    rng.shuffle(arms)
    lift = rng.choice([0, 10, 25])
    shrink = rng.choice([1, 1, 1, 3, 8])
    ids = rng.sample(range(100), len(arms))
    items = [{"id": "i%02d" % i, "arm": a, "scores": [min(100, rng.randint(0, 100) + (lift if a == "a" else 0)) // shrink for _ in fm]}
             for a, i in zip(arms, ids)]

    def sub(xs):
        return rng.sample(xs, rng.randint(1, min(3, len(xs))))
    pools = {"format": fm, "scale": [100, 99, 50, 20, 10, 5, 4, 3, 2], "threshold": ["1/2", "3/5", "2/5", "1/3", "0", "1", "9/10", "1/10"],
             "order": ["asc", "desc", "odd_first"], "sample_n": list(range(1, min(na, nb) + 1)), "rule": ["rate_gap", "ratio_band", "mean_gap"]}
    dims = {}
    for d in proto.DIMS:
        lv = sub(pools[d])
        dims[d] = {"levels": lv, "base": rng.choice(lv)}
    hm = rng.choice(["0", "1/20", "1/10", "1/5"])
    em = rng.choice(["1/4", "1/3", "1/2", "2/3", "1"])
    return {"schema": "w56-multiverse/1", "formats": fm, "items": items, "dims": dims,
            "band": rng.choice(["0", "1/20", "1/10", "1/5", "1/3"]), "ratio_floor": rng.choice(["1/2", "3/4", "4/5", "1"]),
            "healthy_max": hm, "escalate_min": em, "on_unmeasured": "HOLD"}


def corpus():
    rng = random.Random(56)
    return [gen(rng) for _ in range(DOCS)]


class TestOracle(unittest.TestCase):
    def test_oracle_agreement(self):
        eq = cells = 0
        rules, orders, unm = set(), set(), 0
        for doc in corpus():
            m = proto.validate(proto.parse_text(json.dumps(doc)))
            got = proto.report(m)[1]
            want, n = oracle.lines(doc)
            self.assertEqual(got, want)
            eq += 1
            cells += n
            rules |= set(doc["dims"]["rule"]["levels"])
            orders |= set(doc["dims"]["order"]["levels"])
            unm += got[1].split("unmeasured=")[1] != "0" or got[1].startswith("baseline=UNMEASURED")
        self.assertEqual(eq, DOCS)
        self.assertEqual(rules, set(proto.RULES))
        self.assertEqual(orders, set(proto.ORDERS))
        self.assertGreater(unm, 0)

    def test_invariants(self):
        for doc in corpus()[: (150 if QUICK else DOCS)]:
            m = proto.validate(proto.parse_text(json.dumps(doc)))
            r = proto.analyse(m)
            g = proto.gate(m, r)
            prod = 1
            for d in proto.DIMS:
                prod *= len(m["dims"][d][0])
            self.assertEqual(r["cells"], prod)
            self.assertEqual(r["measured"] + r["unmeasured"], r["cells"] - 1)
            if r["flips"] is not None:
                self.assertLessEqual(r["flips"], r["measured"])
                self.assertLessEqual(r["revs"], r["flips"])
                if g["sweep_flips"]:
                    self.assertGreater(r["flips"], 0)
                if r["flips"] > 0 and r["unmeasured"] == 0:
                    self.assertTrue(any(f > 0 for f, _, _ in r["pair"].values()))
            if g["interaction"] == "true":
                self.assertEqual(g["sweep_flips"], 0)
                self.assertGreater(r["flips"], 0)
            for d in proto.DIMS:
                L = len(m["dims"][d][0])
                self.assertEqual(r["pair"][d][1] + r["pair"][d][2], (r["cells"] // L) * L * (L - 1) // 2)
            rev = dict(doc, items=doc["items"][::-1])
            self.assertEqual(proto.report(proto.validate(proto.parse_text(json.dumps(rev))))[1], proto.report(m)[1])


if __name__ == "__main__":
    unittest.main()
