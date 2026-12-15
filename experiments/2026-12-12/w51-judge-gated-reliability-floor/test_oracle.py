import os
import sys
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle  # noqa: E402
import reliability_floor as gate  # noqa: E402


def mk(N, A, n1, x1, n0, x0, K=1, K_cal=1, design="random_subsample", attested=True, floor="0.5", tol="0.05", mpc=30):
    pairs = [[1, 1]] * x1 + [[0, 1]] * (n1 - x1) + [[1, 0]] * x0 + [[0, 0]] * (n0 - x0)
    return {"estimand": "item_fixed", "K": K, "gated": {"accepted": A, "n": N}, "gold_design": design,
            "calibration": {"K_cal": K_cal, "judge_id": "g", "gold_source": "grid", "calibrated_on": "2026-12-12",
                            "attested_random_or_stratified_from_gated": attested, "pairs": pairs},
            "j_floor": Fraction(floor), "min_per_class": mpc, "slip_tolerance": Fraction(tol),
            "on_expiry": "HOLD", "on_unmeasured": "HOLD"}


def gate_reasons(c):
    F, L = gate.evaluate(c)
    return L[-1].split(" ")[1], sorted(set(f[1] for f in F))


class CrossCheck(unittest.TestCase):
    def test_fixtures_agree_with_oracle(self):
        fix = os.path.join(HERE, "fixtures")
        n = 0
        for name in sorted(os.listdir(fix)):
            p = os.path.join(fix, name, "case.json")
            if name == "deny" or not os.path.exists(p):
                continue
            c = gate.validate(gate.load(p))
            self.assertEqual(gate_reasons(c), oracle.reasons(c), name)
            n += 1
        self.assertGreaterEqual(n, 35)

    def test_grid_agrees_with_oracle(self):
        n = 0
        for n1 in (0, 29, 30, 60):
            for n0 in (0, 29, 30, 60):
                if n1 + n0 == 0:
                    continue
                for x1 in sorted({0, n1 // 2, n1}):
                    for x0 in sorted({0, n0 // 3, n0}):
                        for A in (0, 300, 700, 1000):
                            for K_cal in (1, 2):
                                for design in ("random_subsample", "class_stratified"):
                                    c = gate.validate(mk(1000, A, n1, x1, n0, x0, K_cal=K_cal, design=design,
                                                         attested=(A != 700), floor="0.3"))
                                    self.assertEqual(gate_reasons(c), oracle.reasons(c), (n1, x1, n0, x0, A, K_cal, design))
                                    n += 1
        self.assertGreater(n, 1000)


if __name__ == "__main__":
    unittest.main()
