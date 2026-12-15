#!/usr/bin/env python3
"""Toy multi-agent debate as public-goods / deposit-refund (arXiv 2612.18151 sketch)."""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass
from typing import Iterable, List, Sequence, Tuple

# --- defaults ---
N = 4
B = 1.0
R = 2.0
C = 1.0
P_H = 0.95
Q = 0.10
DEPOSIT_DEFAULT = 1.0

Profile = Tuple[bool, ...]  # True = honest (H), False = free-rider (F)


@dataclass(frozen=True)
class Params:
    n: int = N
    b: float = B
    r: float = R
    c: float = C
    d: float = 0.0
    p_h: float = P_H
    q: float = Q

    @property
    def marginal_return(self) -> float:
        return self.r * self.b / self.n

    def d_star(self) -> float:
        """Smallest d making H strictly dominant (deposit mechanism)."""
        denom = self.p_h - self.q
        if denom <= 0:
            raise ValueError("p_h must exceed q for a positive d*")
        return (self.c - self.marginal_return) / denom


def h_count(profile: Profile) -> int:
    return sum(profile)


def expected_payoffs(profile: Profile, par: Params) -> Tuple[float, ...]:
    """Expected payoffs (deposit randomness averaged); forfeited deposits are burned."""
    hc = h_count(profile)
    public = par.r * par.b * hc / par.n
    out: List[float] = []
    for honest in profile:
        cost = par.c if honest else 0.0
        ok_prob = par.p_h if honest else par.q
        deposit_term = -par.d * (1.0 - ok_prob)
        out.append(public - cost + deposit_term)
    return tuple(out)


def deviation_gain(
    profile: Profile, agent: int, to_honest: bool, par: Params
) -> float:
    """Change in agent's expected payoff from unilateral switch to to_honest."""
    if profile[agent] == to_honest:
        return 0.0
    new = list(profile)
    new[agent] = to_honest
    new_profile = tuple(new)
    return expected_payoffs(new_profile, par)[agent] - expected_payoffs(profile, par)[agent]


def is_pure_nash(profile: Profile, par: Params) -> bool:
    for i in range(par.n):
        if profile[i]:
            if deviation_gain(profile, i, False, par) > 1e-12:
                return False
        else:
            if deviation_gain(profile, i, True, par) > 1e-12:
                return False
    return True


def all_profiles(n: int = N) -> List[Profile]:
    return [tuple(bits) for bits in itertools.product((False, True), repeat=n)]


def pure_nash_equilibria(par: Params) -> List[Profile]:
    return [p for p in all_profiles(par.n) if is_pure_nash(p, par)]


def profile_label(profile: Profile) -> str:
    return "".join("H" if h else "F" for h in profile)


def marginal_honest_incentive(par: Params) -> float:
    """Expected gain from a single F->H switch (finite N, expected deposit terms)."""
    return par.r * par.b / par.n - par.c + par.d * (par.p_h - par.q)


def discrete_replicator(
    x0: float,
    par: Params,
    steps: int = 500,
    eta: float = 0.25,
) -> float:
    """Discrete replicator on H-fraction using finite-N marginal switch incentive."""
    x = min(max(x0, 1e-9), 1.0 - 1e-9)
    inc = marginal_honest_incentive(par)
    for _ in range(steps):
        x = x + eta * x * (1.0 - x) * inc
        x = min(max(x, 0.0), 1.0)
    return x


def best_response_dynamics(
    rng: random.Random,
    par: Params,
    steps: int = 200,
) -> Profile:
    profile = tuple(rng.choice([False, True]) for _ in range(par.n))
    for _ in range(steps):
        changed = False
        order = list(range(par.n))
        rng.shuffle(order)
        for i in order:
            gain_h = deviation_gain(profile, i, True, par)
            gain_f = deviation_gain(profile, i, False, par)
            if gain_h > gain_f + 1e-12 and not profile[i]:
                profile = tuple(
                    True if j == i else profile[j] for j in range(par.n)
                )
                changed = True
            elif gain_f > gain_h + 1e-12 and profile[i]:
                profile = tuple(
                    False if j == i else profile[j] for j in range(par.n)
                )
                changed = True
        if not changed:
            break
    return profile


def monte_carlo_profile_payoffs(
    profile: Profile,
    par: Params,
    rounds: int,
    seed: int,
) -> Tuple[float, ...]:
    rng = random.Random(seed)
    totals = [0.0] * par.n
    hc = h_count(profile)
    public = par.r * par.b * hc / par.n
    for _ in range(rounds):
        for i, honest in enumerate(profile):
            cost = par.c if honest else 0.0
            ok_prob = par.p_h if honest else par.q
            refunded = rng.random() < ok_prob
            refund = par.d if refunded else 0.0
            # Posted d; refund if the check clears; forfeited deposits burned (not redistributed).
            net_deposit = -par.d + refund
            totals[i] += public - cost + net_deposit
    return tuple(t / rounds for t in totals)


def sweep_d(
    par: Params,
    d_values: Iterable[float],
    q_values: Sequence[float] | None = None,
) -> List[Tuple[float, float | None, str, List[str]]]:
    """Returns rows (d, q or None, ne_summary, ne_labels)."""
    if q_values is None:
        q_values = [par.q]
    rows: List[Tuple[float, float | None, str, List[str]]] = []
    for q in q_values:
        for d in d_values:
            p = Params(n=par.n, b=par.b, r=par.r, c=par.c, d=d, p_h=par.p_h, q=q)
            nes = pure_nash_equilibria(p)
            labels = sorted(profile_label(x) for x in nes)
            if len(nes) == 1:
                summary = f"unique {labels[0]}"
            else:
                summary = f"{len(nes)} NE: " + ", ".join(labels)
            rows.append((d, q if len(q_values) > 1 else None, summary, labels))
    return rows


def flip_d_on_grid(par: Params, d_step: float = 0.05, d_max: float = 1.5) -> float | None:
    """Smallest grid d > d* where unique NE is all-H (FFFF->HHHH)."""
    d_star = par.d_star()
    d = 0.0
    all_h = tuple(True for _ in range(par.n))
    while d <= d_max + 1e-9:
        if d > d_star + 1e-9:
            p = Params(n=par.n, b=par.b, r=par.r, c=par.c, d=d, p_h=par.p_h, q=par.q)
            nes = pure_nash_equilibria(p)
            if nes == [all_h]:
                return round(d, 2)
        d = round(d + d_step, 10)
    return None


def main() -> None:
    baseline = Params(d=0.0)
    deposit = Params(d=1.0)
    below = Params(d=0.4)

    print("=== Multi-agent debate free-rider toy (deposit-refund sketch) ===")
    print(f"N={N}, b={B}, r={R}, c={C}, p_h={P_H}, q={Q}")
    print(f"Marginal private return r*b/N = {baseline.marginal_return:.4f} (< c => F dominant without deposit)")
    d_star = baseline.d_star()
    print(f"d* = (c - r*b/N)/(p_h - q) = {d_star:.4f}")

    def ne_line(par: Params, title: str) -> None:
        nes = pure_nash_equilibria(par)
        labs = [profile_label(p) for p in nes]
        print(f"{title}: {len(nes)} pure NE -> {', '.join(sorted(labs))}")

    ne_line(baseline, "Baseline (d=0)")
    ne_line(deposit, "Deposit-refund (d=1.0)")
    ne_line(below, "Below threshold (d=0.4)")

    rng = random.Random(42)
    br_base = best_response_dynamics(rng, baseline)
    br_dep = best_response_dynamics(rng, deposit)
    print(f"Best-response attractor baseline: {profile_label(br_base)}")
    print(f"Best-response attractor deposit d=1.0: {profile_label(br_dep)}")

    for x0 in (0.5, 0.1, 0.9):
        xb = discrete_replicator(x0, baseline)
        xd = discrete_replicator(x0, deposit)
        print(f"Replicator x0={x0}: baseline end x={xb:.4f}, deposit d=1 end x={xd:.4f}")

    par_mc = deposit
    prof_all_h = tuple(True for _ in range(N))
    prof_all_f = tuple(False for _ in range(N))
    exp_h = expected_payoffs(prof_all_h, par_mc)
    mc_h = monte_carlo_profile_payoffs(prof_all_h, par_mc, 20_000, 20261215)
    print("Monte Carlo all-H vs expected (d=1.0, 20k rounds, seed 20261215):")
    for i, (e, m) in enumerate(zip(exp_h, mc_h)):
        print(f"  agent {i}: expected={e:.5f} mc={m:.5f} diff={abs(e-m):.5f}")

    d_grid = [round(i * 0.05, 2) for i in range(int(1.5 / 0.05) + 1)]
    print("\nSweep d (q=0.1), NE summary:")
    print("   d    | NE")
    flip_seen = None
    all_h_label = "HHHH"
    for d, _, summary, labels in sweep_d(baseline, d_grid):
        mark = ""
        if all_h_label in labels and len(labels) == 1 and flip_seen is None:
            if d > d_star:
                flip_seen = d
                mark = "  <-- first grid d > d* with unique all-H"
        print(f" {d:4.2f} | {summary}{mark}")

    print(f"\nFlip point (smallest grid d > d* with unique all-H): {flip_d_on_grid(baseline)}")

    for q_alt in (0.0, 0.3, 0.5):
        p_alt = Params(d=1.0, q=q_alt)
        nes = pure_nash_equilibria(p_alt)
        print(f"Optional q={q_alt}, d=1.0 NE: {', '.join(sorted(profile_label(x) for x in nes))}")


if __name__ == "__main__":
    main()
