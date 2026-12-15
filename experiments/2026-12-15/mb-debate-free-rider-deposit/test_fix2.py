#!/usr/bin/env python3
"""Checker R0 FIX-2 independent regression tests."""
from __future__ import annotations

import io
import random
import unittest
from contextlib import redirect_stdout

from sim import (
    N,
    Params,
    best_response_dynamics,
    discrete_replicator,
    flip_d_on_grid,
    main,
    profile_label,
    pure_nash_equilibria,
    sweep_d,
)


def closed_form_d_star(par: Params) -> float:
    return (par.c - par.r * par.b / par.n) / (par.p_h - par.q)


def replicator_closed_form(x0: float, par: Params, steps: int = 500, eta: float = 0.25) -> float:
    """Independent reference for marginal-incentive discrete replicator."""
    inc = par.r * par.b / par.n - par.c + par.d * (par.p_h - par.q)
    x = min(max(x0, 1e-9), 1.0 - 1e-9)
    for _ in range(steps):
        x = x + eta * x * (1.0 - x) * inc
        x = min(max(x, 0.0), 1.0)
    return x


class TestFix2(unittest.TestCase):
    def test_d_star_defaults_and_two_other_pairs(self) -> None:
        self.assertAlmostEqual(Params().d_star(), 10 / 17, places=12)
        for p_h, q in ((0.9, 0.2), (0.99, 0.05)):
            par = Params(p_h=p_h, q=q)
            self.assertAlmostEqual(par.d_star(), closed_form_d_star(par), places=12)

    def test_flip_grid_and_d_star_bracket(self) -> None:
        par = Params()
        d_star = par.d_star()
        self.assertEqual(flip_d_on_grid(par), 0.60)
        self.assertGreater(d_star, 0.55)
        self.assertLess(d_star, 0.60)

    def test_ne_epsilon_around_d_star(self) -> None:
        par = Params()
        d_star = par.d_star()
        all_f = tuple(False for _ in range(N))
        all_h = tuple(True for _ in range(N))
        below = Params(d=d_star - 1e-6)
        above = Params(d=d_star + 1e-6)
        self.assertEqual(pure_nash_equilibria(below), [all_f])
        self.assertEqual(pure_nash_equilibria(above), [all_h])

    def test_q_sweep_at_d_one(self) -> None:
        par = Params(d=1.0)
        rows = sweep_d(par, d_values=[1.0], q_values=[0.0, 0.3, 0.5])
        by_q = {q: labels for _, q, _, labels in rows}
        self.assertEqual(by_q[0.0], ["HHHH"])
        self.assertEqual(by_q[0.3], ["HHHH"])
        self.assertEqual(by_q[0.5], ["FFFF"])

    def test_best_response_ten_seeds(self) -> None:
        baseline = Params(d=0.0)
        deposit = Params(d=1.0)
        all_f = tuple(False for _ in range(N))
        all_h = tuple(True for _ in range(N))
        for seed in range(10):
            rng = random.Random(seed)
            self.assertEqual(best_response_dynamics(rng, baseline), all_f)
            rng = random.Random(seed + 100)
            self.assertEqual(best_response_dynamics(rng, deposit), all_h)

    def test_profile_label_hfff(self) -> None:
        self.assertEqual(profile_label((True, False, False, False)), "HFFF")

    def test_main_golden_lines(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            main()
        out = buf.getvalue()
        self.assertIn("FFFF", out)
        self.assertIn("HHHH", out)
        self.assertIn("0.5882", out)
        self.assertIn("Flip point (smallest grid d > d* with unique all-H): 0.6", out)

    def test_replicator_at_d_six_tenths(self) -> None:
        par = Params(d=0.6)
        x = discrete_replicator(0.5, par)
        expected = replicator_closed_form(0.5, par)
        self.assertAlmostEqual(x, expected, places=12)
        self.assertAlmostEqual(x, 0.7774, delta=1e-3)

    def test_flip_grid_q_three_tenths(self) -> None:
        self.assertEqual(flip_d_on_grid(Params(q=0.3)), 0.80)


if __name__ == "__main__":
    unittest.main()
