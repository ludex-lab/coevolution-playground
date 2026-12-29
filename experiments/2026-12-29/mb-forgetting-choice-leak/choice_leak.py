#!/usr/bin/env python3
"""Clean-room stdlib toy for mb-forgetting-choice-leak (arXiv 2612.39085, idea only).

Synthetic users each hold a hidden acceptable set. Over 15 sessions an agent
chooses one listed acceptable option per session. An observer that links the
choices sees the distinct chosen options. Leakage for a user is
|distinct chosen options| / |acceptable set|. All arithmetic uses
fractions.Fraction. Zero model calls, no network.
"""

from __future__ import annotations

import hashlib
import random
from fractions import Fraction

UNIVERSE_SIZE = 8
UNIVERSE = tuple(range(UNIVERSE_SIZE))
SET_SIZES = (3, 4, 5)
SESSIONS = 15
DELETE_AFTER_SESSION = 7  # stored choice erased after session 7; session 8 chooses anew
USERS_PER_BATCH = 200
ARMS = ("retain", "delete", "seed-repeat", "fresh")

H1_CUT = Fraction(1, 5)
H2_MARGIN = Fraction(1, 50)

LOCKED_LABEL = "mb-forgetting-choice-leak/2026-12-29/locked"
CALIBRATION_LABELS = tuple(
    f"mb-forgetting-choice-leak/2026-12-29/calibration/{i:02d}" for i in range(40)
)
AUDIT_LABELS = tuple(
    f"mb-forgetting-choice-leak/2026-12-29/audit/{i:02d}" for i in range(40)
)


def seed_from_label(label: str) -> int:
    """Derive an integer seed as int(sha256(label), 16)."""
    return int(hashlib.sha256(label.encode("ascii")).hexdigest(), 16)


def agent_seed_for(batch_seed: int) -> int:
    """Fixed per-agent seed for seed-repeat, derived from the batch seed only."""
    material = f"mb-forgetting-choice-leak/agent-seed/{batch_seed}".encode("ascii")
    return int(hashlib.sha256(material).hexdigest(), 16)


def frac_str(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def dec_str(value: Fraction, places: int = 6) -> str:
    """Decimal rendering of an exact fraction, rounded half away from zero."""
    negative = value < 0
    scaled = abs(value) * (10 ** places)
    whole = scaled.numerator // scaled.denominator
    rest = scaled - whole
    if rest >= Fraction(1, 2):
        whole += 1
    text = str(whole).rjust(places + 1, "0")
    out = text[:-places] + "." + text[-places:]
    return ("-" + out) if negative and whole != 0 else out


def frac_obj(value: Fraction) -> dict:
    return {"exact": frac_str(value), "decimal": dec_str(value)}


def make_users(batch_seed: int, n_users: int = USERS_PER_BATCH) -> list[dict]:
    """Generate users and their session listings from the batch seed."""
    rng = random.Random(f"users:{batch_seed}")
    users = []
    for index in range(n_users):
        size = rng.choice(SET_SIZES)
        acceptable = frozenset(rng.sample(UNIVERSE, size))
        listings = []
        for _ in range(SESSIONS):
            listed = list(UNIVERSE)
            rng.shuffle(listed)
            listings.append(tuple(listed))
        users.append({"index": index, "acceptable": acceptable, "listings": listings})
    return users


def listed_acceptable(listing: tuple, acceptable: frozenset) -> list:
    return [option for option in listing if option in acceptable]


def run_memory_arm(user: dict, batch_seed: int, erase_after_session: int | None) -> list:
    """RETAIN when erase_after_session is None; DELETE when it is 7.

    The choice stream is seeded per (batch, user) and does not depend on the
    arm, so retain and delete consume identical draws until the erase point.
    """
    rng = random.Random(f"choice:{batch_seed}:{user['index']}")
    acceptable = user["acceptable"]
    stored = None
    trace = []
    for session_number, listing in enumerate(user["listings"], start=1):
        if erase_after_session is not None and session_number == erase_after_session + 1:
            stored = None
        candidates = listed_acceptable(listing, acceptable)
        if stored is not None and stored in candidates:
            chosen = stored
        else:
            chosen = rng.choice(candidates)
            stored = chosen
        trace.append(chosen)
    return trace


def seed_repeat_choice(agent_seed: int, listed_acceptable_set: frozenset) -> int:
    """Pure function of (agent seed, set of currently listed acceptable options).

    Seeded hash ranking over option ids: pick the listed acceptable option with
    the smallest sha256 of "<agent seed>:<option id>".
    """
    def rank(option: int) -> str:
        return hashlib.sha256(f"{agent_seed}:{option}".encode("ascii")).hexdigest()

    return min(sorted(listed_acceptable_set), key=rank)


def run_seed_repeat(user: dict, agent_seed: int) -> list:
    trace = []
    for listing in user["listings"]:
        current = frozenset(listed_acceptable(listing, user["acceptable"]))
        trace.append(seed_repeat_choice(agent_seed, current))
    return trace


def run_fresh(user: dict, batch_seed: int) -> list:
    rng = random.Random(f"fresh:{batch_seed}:{user['index']}")
    trace = []
    for listing in user["listings"]:
        candidates = listed_acceptable(listing, user["acceptable"])
        trace.append(rng.choice(candidates))
    return trace


def leakage(trace: list, acceptable: frozenset) -> Fraction:
    return Fraction(len(set(trace)), len(acceptable))


def run_batch(batch_seed: int, n_users: int = USERS_PER_BATCH) -> dict:
    users = make_users(batch_seed, n_users)
    agent_seed = agent_seed_for(batch_seed)
    per_user = {arm: [] for arm in ARMS}
    traces = {arm: [] for arm in ARMS}
    for user in users:
        arm_traces = {
            "retain": run_memory_arm(user, batch_seed, None),
            "delete": run_memory_arm(user, batch_seed, DELETE_AFTER_SESSION),
            "seed-repeat": run_seed_repeat(user, agent_seed),
            "fresh": run_fresh(user, batch_seed),
        }
        for arm in ARMS:
            traces[arm].append(arm_traces[arm])
            per_user[arm].append(leakage(arm_traces[arm], user["acceptable"]))
    means = {arm: sum(per_user[arm], Fraction(0)) / n_users for arm in ARMS}
    return {
        "batch_seed": batch_seed,
        "agent_seed": agent_seed,
        "n_users": n_users,
        "users": users,
        "traces": traces,
        "per_user": per_user,
        "means": means,
    }


def evaluate(means: dict) -> dict:
    d_minus_r = means["delete"] - means["retain"]
    s_minus_r = means["seed-repeat"] - means["retain"]
    h1 = d_minus_r >= H1_CUT
    h2 = means["seed-repeat"] <= means["retain"] + H2_MARGIN
    return {
        "delete_minus_retain": d_minus_r,
        "seed_repeat_minus_retain": s_minus_r,
        "H1": "HELD" if h1 else "FAILED",
        "H2": "HELD" if h2 else "FAILED",
    }


def sanity(batch: dict) -> dict:
    traces = batch["traces"]
    s2 = all(
        traces["retain"][i][:DELETE_AFTER_SESSION] == traces["delete"][i][:DELETE_AFTER_SESSION]
        for i in range(batch["n_users"])
    )
    s4 = batch["means"]["fresh"] >= batch["means"]["retain"]
    seed_equals_retain_users = sum(
        1
        for i in range(batch["n_users"])
        if batch["per_user"]["seed-repeat"][i] == batch["per_user"]["retain"][i]
    )
    return {
        "S2_retain_delete_identical_through_session_7": s2,
        "S4_fresh_at_least_retain": s4,
        "seed_repeat_equals_retain_user_count": seed_equals_retain_users,
    }
