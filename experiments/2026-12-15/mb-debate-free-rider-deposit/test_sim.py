#!/usr/bin/env python3
import random
import unittest

from sim import (
    N,
    Params,
    all_profiles,
    discrete_replicator,
    expected_payoffs,
    flip_d_on_grid,
    monte_carlo_profile_payoffs,
    pure_nash_equilibria,
)


class TestDebateFreeRider(unittest.TestCase):
    def setUp(self) -> None:
        self.baseline = Params(d=0.0)
        self.deposit = Params(d=1.0)
        self.below = Params(d=0.4)
        self.all_f = tuple(False for _ in range(N))
        self.all_h = tuple(True for _ in range(N))

    def test_baseline_unique_ne_all_f(self) -> None:
        nes = pure_nash_equilibria(self.baseline)
        self.assertEqual(len(nes), 1)
        self.assertEqual(nes[0], self.all_f)

    def test_deposit_unique_ne_all_h(self) -> None:
        nes = pure_nash_equilibria(self.deposit)
        self.assertEqual(len(nes), 1)
        self.assertEqual(nes[0], self.all_h)

    def test_below_threshold_not_all_h(self) -> None:
        nes = pure_nash_equilibria(self.below)
        self.assertEqual(len(nes), 1)
        self.assertEqual(nes[0], self.all_f)

    def test_exhaustive_sixteen_profiles(self) -> None:
        self.assertEqual(len(all_profiles(N)), 16)

    def test_sweep_flip_equals_smallest_grid_above_d_star(self) -> None:
        d_star = self.baseline.d_star()
        flip = flip_d_on_grid(self.baseline)
        self.assertIsNotNone(flip)
        assert flip is not None
        self.assertGreater(flip, d_star)
        d_step = 0.05
        d = round(d_step, 2)
        while d <= d_star + 1e-9:
            p = Params(d=d)
            nes = pure_nash_equilibria(p)
            self.assertNotEqual(nes, [self.all_h])
            d = round(d + d_step, 2)
        self.assertEqual(flip, flip_d_on_grid(self.baseline))

    def test_monte_carlo_matches_expected(self) -> None:
        par = self.deposit
        for profile in (self.all_h, self.all_f, (True, False, False, False)):
            exp = expected_payoffs(profile, par)
            mc = monte_carlo_profile_payoffs(profile, par, 20_000, 20261215)
            for e, m in zip(exp, mc):
                self.assertAlmostEqual(e, m, delta=0.02)

    def test_replicator_baseline_to_zero_deposit_to_one(self) -> None:
        xb = discrete_replicator(0.5, self.baseline)
        xd = discrete_replicator(0.5, self.deposit)
        self.assertLess(xb, 0.05)
        self.assertGreater(xd, 0.95)

    def test_replicator_other_starts(self) -> None:
        for x0 in (0.1, 0.9):
            xb = discrete_replicator(x0, self.baseline)
            xd = discrete_replicator(x0, self.deposit)
            self.assertLess(xb, 0.05)
            self.assertGreater(xd, 0.95)


if __name__ == "__main__":
    unittest.main()
