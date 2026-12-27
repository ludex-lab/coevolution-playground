"""Clean-room stdlib synthetic simulator for mb-forget-stale-history.

Toy only, not a paper reproduction (idea from arXiv 2612.41181).
All rates, probabilities, and cutoffs use exact fractions.Fraction arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import random
from typing import Dict, List, Sequence, Tuple

MASTER_SEED_STRING = "mb-2026-12-27/forget-stale-history"
MASTER_SEED = int(
    hashlib.sha256(MASTER_SEED_STRING.encode("utf-8")).hexdigest()[:8],
    16,
)

CAL_SEED_START = 20001
CAL_SEED_COUNT = 300
AUDIT_SEED_START = 60001
AUDIT_SEED_COUNT = 500

N_PER_BRANCH = 120
TOTAL_EPISODES = 2 * N_PER_BRANCH
TAU = Fraction(1, 2)

P_SLIP_RETAIN = Fraction(20, 100)
P_SLIP_CLEAR = Fraction(70, 100)
P_HOLD_RETAIN = Fraction(83, 100)
P_HOLD_CLEAR = Fraction(28, 100)

H1_MAX_OVERALL_GAP = Fraction(1, 30)
H1_MIN_SLIP_GAIN = Fraction(11, 24)
H1_MIN_HOLD_LOSS = Fraction(1, 2)
H2_MIN_MARGIN = Fraction(41, 240)
H3_MIN_ADVANTAGE_DIFF = Fraction(1, 120)

POLICIES: Tuple[str, ...] = (
    "always_keep",
    "always_clear",
    "selective",
    "shuffled",
)
BRANCHES: Tuple[str, ...] = ("slip", "hold")


@dataclass(frozen=True)
class Episode:
    branch: str
    obs_mismatch: Fraction
    outcome_u: int


@dataclass(frozen=True)
class PolicyMetrics:
    policy: str
    slip_success: Fraction
    hold_success: Fraction
    overall_success: Fraction
    slip_count: int
    hold_count: int
    clear_count: int
    clear_rate: Fraction
    slip_clear_count: int
    hold_clear_count: int
    slip_clear_rate: Fraction
    hold_clear_rate: Fraction

    def to_dict(self) -> Dict[str, object]:
        return {
            "policy": self.policy,
            "slip_success": frac_str(self.slip_success),
            "hold_success": frac_str(self.hold_success),
            "overall_success": frac_str(self.overall_success),
            "slip_count": self.slip_count,
            "hold_count": self.hold_count,
            "clear_count": self.clear_count,
            "clear_rate": frac_str(self.clear_rate),
            "slip_clear_count": self.slip_clear_count,
            "hold_clear_count": self.hold_clear_count,
            "slip_clear_rate": frac_str(self.slip_clear_rate),
            "hold_clear_rate": frac_str(self.hold_clear_rate),
        }


def frac_str(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def frac_pct(value: Fraction) -> str:
    scaled = value * 100
    dec = (scaled.numerator * 100 + scaled.denominator // 2) // scaled.denominator
    mag = abs(dec)
    whole = mag // 100
    cents = mag % 100
    sign = "-" if dec < 0 else ""
    return f"{sign}{whole}.{cents:02d}%"


def _draw_obs_mismatch(rng: random.Random, branch: str) -> Fraction:
    base = sum(rng.randrange(0, 26) for _ in range(4))
    if branch == "hold":
        val = max(0, base - 16)
    elif branch == "slip":
        val = min(100, base + 16)
    else:
        raise ValueError(f"unknown branch: {branch}")
    return Fraction(val, 100)


def generate_episodes(seed: int, n_per_branch: int = N_PER_BRANCH) -> List[Episode]:
    rng = random.Random(seed)
    episodes: List[Episode] = []
    for branch in BRANCHES:
        for _ in range(n_per_branch):
            mismatch = _draw_obs_mismatch(rng, branch)
            outcome_u = rng.randrange(0, 100)
            episodes.append(Episode(branch=branch, obs_mismatch=mismatch, outcome_u=outcome_u))
    return episodes


def _evaluate_clears(
    policy: str,
    episodes: Sequence[Episode],
    clears: Sequence[bool],
    n_per_branch: int,
) -> PolicyMetrics:
    if len(episodes) != len(clears):
        raise ValueError("episode and clear lengths differ")
    slip_ok = 0
    hold_ok = 0
    slip_clears = 0
    hold_clears = 0
    for ep, cleared in zip(episodes, clears):
        if ep.branch == "slip":
            if cleared:
                slip_clears += 1
            prob = P_SLIP_CLEAR if cleared else P_SLIP_RETAIN
            if Fraction(ep.outcome_u, 100) < prob:
                slip_ok += 1
        else:
            if cleared:
                hold_clears += 1
            prob = P_HOLD_CLEAR if cleared else P_HOLD_RETAIN
            if Fraction(ep.outcome_u, 100) < prob:
                hold_ok += 1
    total_ep = 2 * n_per_branch
    total_clears = slip_clears + hold_clears
    return PolicyMetrics(
        policy=policy,
        slip_success=Fraction(slip_ok, n_per_branch),
        hold_success=Fraction(hold_ok, n_per_branch),
        overall_success=Fraction(slip_ok + hold_ok, total_ep),
        slip_count=slip_ok,
        hold_count=hold_ok,
        clear_count=total_clears,
        clear_rate=Fraction(total_clears, total_ep),
        slip_clear_count=slip_clears,
        hold_clear_count=hold_clears,
        slip_clear_rate=Fraction(slip_clears, n_per_branch),
        hold_clear_rate=Fraction(hold_clears, n_per_branch),
    )


def run_seed(
    seed: int,
    tau: Fraction = TAU,
    n_per_branch: int = N_PER_BRANCH,
) -> Dict[str, PolicyMetrics]:
    episodes = generate_episodes(seed, n_per_branch=n_per_branch)
    sel_clears = [ep.obs_mismatch >= tau for ep in episodes]
    shuf_rng = random.Random(seed ^ 0x5A5A5A5A)
    shuf_clears = list(sel_clears)
    shuf_rng.shuffle(shuf_clears)
    return {
        "always_keep": _evaluate_clears("always_keep", episodes, [False] * len(episodes), n_per_branch),
        "always_clear": _evaluate_clears("always_clear", episodes, [True] * len(episodes), n_per_branch),
        "selective": _evaluate_clears("selective", episodes, sel_clears, n_per_branch),
        "shuffled": _evaluate_clears("shuffled", episodes, shuf_clears, n_per_branch),
    }


def evaluate_hypotheses(metrics: Dict[str, PolicyMetrics]) -> Dict[str, Dict[str, object]]:
    ak = metrics["always_keep"]
    ac = metrics["always_clear"]
    sel = metrics["selective"]
    shuf = metrics["shuffled"]

    overall_gap = abs(ac.overall_success - ak.overall_success)
    slip_gain = ac.slip_success - ak.slip_success
    hold_loss = ak.hold_success - ac.hold_success
    h1_held = (
        overall_gap <= H1_MAX_OVERALL_GAP
        and slip_gain >= H1_MIN_SLIP_GAIN
        and hold_loss >= H1_MIN_HOLD_LOSS
    )

    margin_vs_ak = sel.overall_success - ak.overall_success
    margin_vs_clear = sel.overall_success - ac.overall_success
    h2_margin = min(margin_vs_ak, margin_vs_clear)
    h2_held = h2_margin >= H2_MIN_MARGIN

    adv_vs_shuf = sel.overall_success - shuf.overall_success
    adv_vs_ak = sel.overall_success - ak.overall_success
    h3_diff = adv_vs_shuf - adv_vs_ak
    h3_held = h3_diff >= H3_MIN_ADVANTAGE_DIFF

    return {
        "H1": {
            "verdict": "HELD" if h1_held else "FAILED",
            "overall_gap": frac_str(overall_gap),
            "slip_gain": frac_str(slip_gain),
            "hold_loss": frac_str(hold_loss),
            "cutoffs": {
                "max_overall_gap": frac_str(H1_MAX_OVERALL_GAP),
                "min_slip_gain": frac_str(H1_MIN_SLIP_GAIN),
                "min_hold_loss": frac_str(H1_MIN_HOLD_LOSS),
            },
        },
        "H2": {
            "verdict": "HELD" if h2_held else "FAILED",
            "min_margin": frac_str(h2_margin),
            "margin_vs_always_keep": frac_str(margin_vs_ak),
            "margin_vs_always_clear": frac_str(margin_vs_clear),
            "cutoff": frac_str(H2_MIN_MARGIN),
        },
        "H3": {
            "verdict": "HELD" if h3_held else "FAILED",
            "advantage_diff": frac_str(h3_diff),
            "advantage_vs_shuffled": frac_str(adv_vs_shuf),
            "advantage_vs_always_keep": frac_str(adv_vs_ak),
            "cutoff": frac_str(H3_MIN_ADVANTAGE_DIFF),
        },
    }


def run_sanity_checks(seed: int) -> Dict[str, Dict[str, object]]:
    first = run_seed(seed, tau=TAU)
    second = run_seed(seed, tau=TAU)
    s1_ok = first == second

    low_tau = run_seed(seed, tau=Fraction(1, 10))
    high_tau = run_seed(seed, tau=Fraction(9, 10))
    s2_ok = (
        low_tau["always_keep"] == high_tau["always_keep"]
        and low_tau["always_clear"] == high_tau["always_clear"]
    )

    s3_ok = first["shuffled"].clear_count == first["selective"].clear_count
    s4_ok = (
        first["always_keep"].clear_count == 0
        and first["always_clear"].clear_count == TOTAL_EPISODES
    )
    return {
        "S1": {
            "name": "deterministic_replay",
            "verdict": "HELD" if s1_ok else "FAILED",
        },
        "S2": {
            "name": "static_policies_ignore_tau",
            "verdict": "HELD" if s2_ok else "FAILED",
        },
        "S3": {
            "name": "shuffled_matches_selective_clear_count",
            "verdict": "HELD" if s3_ok else "FAILED",
            "selective_clear_count": first["selective"].clear_count,
            "shuffled_clear_count": first["shuffled"].clear_count,
        },
        "S4": {
            "name": "static_clear_count_limits",
            "verdict": "HELD" if s4_ok else "FAILED",
            "always_keep_clear_count": first["always_keep"].clear_count,
            "always_clear_clear_count": first["always_clear"].clear_count,
        },
    }


def run_seed_batch(start_seed: int, count: int) -> Dict[str, object]:
    counts = {"H1": 0, "H2": 0, "H3": 0}
    for s in range(start_seed, start_seed + count):
        hyps = evaluate_hypotheses(run_seed(s))
        for key in ("H1", "H2", "H3"):
            if hyps[key]["verdict"] == "HELD":
                counts[key] += 1
    return {
        "start_seed": start_seed,
        "end_seed": start_seed + count - 1,
        "count": count,
        "held_counts": counts,
        "held_rates": {k: frac_str(Fraction(v, count)) for k, v in counts.items()},
        "held_pcts": {k: frac_pct(Fraction(v, count)) for k, v in counts.items()},
    }
