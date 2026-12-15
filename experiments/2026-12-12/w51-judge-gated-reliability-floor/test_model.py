import os
import random
import sys
import unittest
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle  # noqa: E402
import reliability_floor as gate  # noqa: E402
import sim  # noqa: E402

ROWS = [  # pi, Se, Sp, K, rho -> q1, q0, J, r, slip, RG (6 dp, unit: rate)
    (F("0.74"), F("0.95"), F("0.30"), 3, F(0), ("0.999875", "0.973000", "0.026875", "0.992888", "+0.252888", "0.740000")),
    (F("0.74"), F("0.95"), F("0.30"), 1, F(0), ("0.950000", "0.700000", "0.250000", "0.885000", "+0.145000", "0.740000")),
    (F("0.60"), F("0.95"), F("0.80"), 3, F(0), ("0.999875", "0.488000", "0.511875", "0.795125", "+0.195125", "0.600000")),
    (F("0.60"), F("0.95"), F("0.80"), 3, F("0.8"), ("0.959975", "0.257600", "0.702375", "0.679025", "+0.079025", "0.600000")),
    (F("0.60"), F("0.30"), F("0.40"), 1, F(0), ("0.300000", "0.600000", "-0.300000", "0.420000", "-0.180000", "0.600000")),
]


class Model(unittest.TestCase):
    def test_worked_rows(self):
        for pi, se, sp, K, rho, want in ROWS:
            q1, q0 = sim.gate_rates(se, sp, K, rho)
            self.assertEqual((q1, q0), oracle.enumerate_gate(se, sp, K, rho))
            r = sim.reported(pi, q1, q0)
            got = (gate.fmt(q1), gate.fmt(q0), gate.fmt(q1 - q0), gate.fmt(r), gate.fmt_s(r - pi),
                   gate.fmt(sim.rogan_gladen(r, q1, q0)))
            self.assertEqual(got, want)

    def test_all_k_rule_matches_enumeration(self):
        for K in range(1, 7):
            for rho in (F(0), F(1, 2), F(9, 10)):
                self.assertEqual(sim.gate_rates(F("0.9"), F("0.7"), K, rho, "all"),
                                 oracle.enumerate_gate(F("0.9"), F("0.7"), K, rho, "all"))
                self.assertEqual(sim.gate_rates(F("0.9"), F("0.7"), K, rho, "any"),
                                 oracle.enumerate_gate(F("0.9"), F("0.7"), K, rho, "any"))

    def test_iid_extrapolation_fails_under_sticky(self):
        pi, se, sp = F("0.6"), F("0.95"), F("0.8")
        q1, q0 = sim.gate_rates(se, sp, 3, F("0.8"))
        r = sim.reported(pi, q1, q0)
        b1, b0 = sim.iid_baseline(se, sp, 3)
        self.assertEqual(gate.fmt(sim.rogan_gladen(r, b1, b0)), "0.373187")
        self.assertEqual(gate.fmt(sim.rogan_gladen(r, q1, q0)), "0.600000")

    def test_sign_invariant(self):
        falling = [gate.fmt(q1 - q0) for q1, q0 in (sim.gate_rates(F("0.95"), F("0.3"), k) for k in (1, 2, 3))]
        rising = [gate.fmt(q1 - q0) for q1, q0 in (sim.gate_rates(F("0.3"), F("1"), k) for k in (1, 2, 3))]
        self.assertEqual(falling, ["0.250000", "0.087500", "0.026875"])
        self.assertEqual(rising, ["0.300000", "0.510000", "0.657000"])
        for se in (F(k, 10) for k in range(11)):
            for sp in (F(k, 10) for k in range(11)):
                s = se + sp - 1
                for K in range(1, 7):
                    q1, q0 = sim.gate_rates(se, sp, K)
                    j = q1 - q0
                    self.assertEqual((j > 0) - (j < 0), (s > 0) - (s < 0))

    def test_monte_carlo_attempt_level(self):
        rng = random.Random(5151)
        for se, sp, K, rho, rule in ((F("0.95"), F("0.8"), 3, F("0.8"), "any"), (F("0.9"), F("0.9"), 3, F(0), "all")):
            q1, q0 = sim.gate_rates(se, sp, K, rho, rule)
            n = 20000
            pi = F("0.6")
            acc = sum(sim.attempt_gate(rng, 1 if rng.random() < 0.6 else 0, se, sp, K, rho, rule) for _ in range(n))
            r = float(sim.reported(pi, q1, q0))
            self.assertLess(abs(acc / n - r), 4 * (r * (1 - r) / n) ** 0.5)


if __name__ == "__main__":
    unittest.main()
