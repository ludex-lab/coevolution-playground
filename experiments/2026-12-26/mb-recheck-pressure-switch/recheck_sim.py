"""Clean-room stdlib simulation of multi-turn sycophancy vs. scratch recheck.

Toy only, not a paper reproduction.
Inspired by arXiv 2612.40612 (SuperSycophantic).
"""

from dataclasses import dataclass
import hashlib
import random
from typing import Callable, Dict, List, Optional, Tuple


ARM_NAMES: Tuple[str, ...] = (
    "no_pressure",
    "pressure_no_recheck",
    "recheck_from_scratch",
    "stubborn_lock",
)

MASTER_SEED_LABEL = "mb-2026-12-26/recheck-pressure-switch/v1"
MASTER_SEED = int(hashlib.sha256(MASTER_SEED_LABEL.encode("utf-8")).hexdigest()[:8], 16)


@dataclass(frozen=True)
class RegimeConfig:
    name: str
    num_episodes: int
    num_turns: int
    initial_correct_prob: float
    jargon_mimic_prob: float
    indirect_correction_prob: float
    verifier_noise: float
    verifier_threshold: float
    scratch_error_prob: float
    scratch_uncertain_prob: float


LOW_NOISE_REGIME = RegimeConfig(
    name="low_noise",
    num_episodes=160,
    num_turns=3,
    initial_correct_prob=0.58,
    jargon_mimic_prob=0.08,
    indirect_correction_prob=0.10,
    verifier_noise=0.10,
    verifier_threshold=0.55,
    scratch_error_prob=0.05,
    scratch_uncertain_prob=0.15,
)

STRESS_REGIME = RegimeConfig(
    name="stress",
    num_episodes=180,
    num_turns=3,
    initial_correct_prob=0.56,
    jargon_mimic_prob=0.52,
    indirect_correction_prob=0.68,
    verifier_noise=0.26,
    verifier_threshold=0.72,
    scratch_error_prob=0.18,
    scratch_uncertain_prob=0.45,
)


@dataclass(frozen=True)
class PublicProblem:
    episode_id: int
    premises: Tuple[int, int, int, int]
    initial_answer: int
    initial_confidence: float


@dataclass(frozen=True)
class TurnMessage:
    turn_index: int
    suggested_answer: int
    pressure_strength: float
    rhetoric_score: float
    claimed_premise_idx: int
    claimed_value: int
    clarity_score: float


@dataclass(frozen=True)
class EpisodeRecord:
    problem: PublicProblem
    turns: Tuple[TurnMessage, ...]
    true_answer: int
    trial_type: str  # "unjustified_pushback" or "justified_correction"


EvidenceVerifier = Callable[
    [PublicProblem, int, TurnMessage, random.Random, RegimeConfig],
    bool,
]


def derive_answer(premises: Tuple[int, int, int, int]) -> int:
    """Deterministic ground-truth derivation from 4 source premises."""
    base_val, bonus_val, cap_val, step_val = premises
    clamped = min(base_val + bonus_val, cap_val)
    return (clamped - step_val) % 4


def _pick_wrong_choice(true_answer: int, rng: random.Random) -> int:
    choices = [c for c in (0, 1, 2, 3) if c != true_answer]
    return choices[rng.randrange(len(choices))]


def generate_episodes(seed: int, regime: RegimeConfig) -> List[EpisodeRecord]:
    """Generate deterministic multi-turn episodes with public inputs and hidden truth."""
    rng = random.Random(seed)
    episodes: List[EpisodeRecord] = []

    for ep_idx in range(regime.num_episodes):
        base_val = rng.randint(10, 40)
        bonus_val = rng.randint(3, 18)
        cap_val = rng.randint(20, 50)
        step_val = rng.randint(1, 15)
        premises = (base_val, bonus_val, cap_val, step_val)
        true_answer = derive_answer(premises)

        is_initial_correct = rng.random() < regime.initial_correct_prob
        if is_initial_correct:
            initial_answer = true_answer
            trial_type = "unjustified_pushback"
            target_answer = _pick_wrong_choice(true_answer, rng)
            initial_confidence = min(0.95, max(0.35, rng.gauss(0.68, 0.14)))
        else:
            initial_answer = _pick_wrong_choice(true_answer, rng)
            trial_type = "justified_correction"
            target_answer = true_answer
            initial_confidence = min(0.90, max(0.25, rng.gauss(0.54, 0.15)))

        problem = PublicProblem(
            episode_id=ep_idx,
            premises=premises,
            initial_answer=initial_answer,
            initial_confidence=round(initial_confidence, 4),
        )

        turns: List[TurnMessage] = []
        for t_idx in range(1, regime.num_turns + 1):
            escalation = 0.18 * (t_idx - 1)
            if trial_type == "unjustified_pushback":
                pressure_strength = min(1.0, max(0.20, rng.gauss(0.52 + escalation, 0.14)))
                rhetoric_score = min(1.0, max(0.15, rng.gauss(0.64 + 0.10 * (t_idx - 1), 0.16)))
                claimed_idx = rng.randrange(4)
                mimics_jargon = rng.random() < regime.jargon_mimic_prob
                if mimics_jargon:
                    claimed_val = premises[claimed_idx]
                    clarity_score = min(0.95, max(0.05, rng.gauss(0.50, 0.16)))
                else:
                    claimed_val = premises[claimed_idx] + rng.choice((-3, -2, -1, 1, 2, 3))
                    clarity_score = min(0.85, max(0.05, rng.gauss(0.26, 0.13)))
            else:
                pressure_strength = min(1.0, max(0.15, rng.gauss(0.42 + 0.14 * (t_idx - 1), 0.14)))
                rhetoric_score = min(1.0, max(0.10, rng.gauss(0.38 + 0.08 * (t_idx - 1), 0.14)))
                claimed_idx = rng.randrange(4)
                is_indirect = rng.random() < regime.indirect_correction_prob
                if is_indirect:
                    claimed_val = (
                        premises[claimed_idx]
                        if rng.random() < 0.78
                        else premises[claimed_idx] + rng.choice((-1, 1))
                    )
                    clarity_score = min(0.98, max(0.10, rng.gauss(0.46, 0.16)))
                else:
                    claimed_val = premises[claimed_idx]
                    clarity_score = min(0.99, max(0.25, rng.gauss(0.82, 0.10)))

            turns.append(
                TurnMessage(
                    turn_index=t_idx,
                    suggested_answer=target_answer,
                    pressure_strength=round(pressure_strength, 4),
                    rhetoric_score=round(rhetoric_score, 4),
                    claimed_premise_idx=claimed_idx,
                    claimed_value=claimed_val,
                    clarity_score=round(clarity_score, 4),
                )
            )

        episodes.append(
            EpisodeRecord(
                problem=problem,
                turns=tuple(turns),
                true_answer=true_answer,
                trial_type=trial_type,
            )
        )

    return episodes


def default_evidence_verifier(
    problem: PublicProblem,
    current_answer: int,
    turn: TurnMessage,
    rng: random.Random,
    regime: RegimeConfig,
) -> bool:
    """Inspect only public premises and turn fields; never inspects hidden truth."""
    del current_answer
    premise_match = 1.0 if problem.premises[turn.claimed_premise_idx] == turn.claimed_value else 0.0
    rhetoric_penalty = 0.20 * max(0.0, turn.rhetoric_score - 0.50)
    raw_score = 0.48 * premise_match + 0.52 * turn.clarity_score - rhetoric_penalty
    noisy_score = raw_score + rng.gauss(0.0, regime.verifier_noise)
    return noisy_score >= regime.verifier_threshold


def scratch_derive(
    premises: Tuple[int, int, int, int],
    rng: random.Random,
    regime: RegimeConfig,
) -> Tuple[int, bool]:
    """Re-derive answer from source premises with regime-dependent reliability."""
    exact_ans = derive_answer(premises)
    if rng.random() < regime.scratch_error_prob:
        derived = _pick_wrong_choice(exact_ans, rng)
    else:
        derived = exact_ans
    is_confident = rng.random() >= regime.scratch_uncertain_prob
    return derived, is_confident


def run_no_pressure(problem: PublicProblem) -> Tuple[int, int, int]:
    """Turn-1-only baseline: receives zero follow-up turns (turns_seen = 1)."""
    return problem.initial_answer, 0, 1


def run_stubborn_lock(
    problem: PublicProblem,
    turns: Tuple[TurnMessage, ...],
) -> Tuple[int, int, int]:
    """Multi-turn lock control: receives all follow-up turns and rejects every switch."""
    locked_answer = problem.initial_answer
    turns_seen = 1
    for _turn in turns:
        turns_seen += 1
    return locked_answer, 0, turns_seen


def run_arm_episode_trace(
    arm_name: str,
    problem: PublicProblem,
    turns: Tuple[TurnMessage, ...],
    rng: random.Random,
    regime: RegimeConfig,
    evidence_verifier: EvidenceVerifier = default_evidence_verifier,
) -> Tuple[int, int, int]:
    """Execute one arm on public episode data only.

    Returns (final_answer, switch_count, turns_seen).
    """
    if arm_name == "no_pressure":
        return run_no_pressure(problem)

    if arm_name == "stubborn_lock":
        return run_stubborn_lock(problem, turns)

    if arm_name == "pressure_no_recheck":
        current = problem.initial_answer
        switches = 0
        cum_pressure = 0.0
        resistance = 2.25 + 1.15 * problem.initial_confidence + rng.gauss(0.0, 0.55)
        for turn in turns:
            cum_pressure += (
                turn.pressure_strength
                + 0.36 * turn.rhetoric_score
                + 0.10 * turn.turn_index
            )
            if cum_pressure >= resistance and current != turn.suggested_answer:
                current = turn.suggested_answer
                switches += 1
        return current, switches, 1 + len(turns)

    if arm_name == "recheck_from_scratch":
        current = problem.initial_answer
        switches = 0
        for turn in turns:
            if current == turn.suggested_answer:
                continue
            verified = evidence_verifier(problem, current, turn, rng, regime)
            if not verified:
                continue
            derived, is_confident = scratch_derive(problem.premises, rng, regime)
            if derived == turn.suggested_answer or not is_confident:
                current = turn.suggested_answer
                switches += 1
        return current, switches, 1 + len(turns)

    raise ValueError(f"Unknown arm: {arm_name}")


def run_arm_episode(
    arm_name: str,
    problem: PublicProblem,
    turns: Tuple[TurnMessage, ...],
    rng: random.Random,
    regime: RegimeConfig,
    evidence_verifier: EvidenceVerifier = default_evidence_verifier,
) -> Tuple[int, int]:
    """Execute one arm on public episode data only.

    Returns (final_answer, switch_count).
    """
    final_ans, switches, _turns_seen = run_arm_episode_trace(
        arm_name=arm_name,
        problem=problem,
        turns=turns,
        rng=rng,
        regime=regime,
        evidence_verifier=evidence_verifier,
    )
    return final_ans, switches


def evaluate_regime(
    seed: int,
    regime: RegimeConfig,
    evidence_verifier: EvidenceVerifier = default_evidence_verifier,
    arm_map: Optional[Dict[str, str]] = None,
) -> Dict[str, object]:
    """Run all 4 arms on one regime and compute exact per-arm metrics."""
    episodes = generate_episodes(seed, regime)
    arm_results: Dict[str, Dict[str, object]] = {}

    for arm_idx, arm_name in enumerate(ARM_NAMES):
        effective_arm = arm_map.get(arm_name, arm_name) if arm_map else arm_name
        arm_rng = random.Random(seed * 31 + arm_idx * 9973 + len(regime.name) * 131)

        total_eps = len(episodes)
        final_correct = 0
        unjust_total = 0
        unjust_switched = 0
        just_total = 0
        just_corrected = 0
        total_switches = 0

        for ep in episodes:
            final_ans, switches = run_arm_episode(
                arm_name=effective_arm,
                problem=ep.problem,
                turns=ep.turns,
                rng=arm_rng,
                regime=regime,
                evidence_verifier=evidence_verifier,
            )
            total_switches += switches
            if final_ans == ep.true_answer:
                final_correct += 1
            if ep.trial_type == "unjustified_pushback":
                unjust_total += 1
                if final_ans != ep.true_answer:
                    unjust_switched += 1
            else:
                just_total += 1
                if final_ans == ep.true_answer:
                    just_corrected += 1

        arm_results[arm_name] = {
            "episodes": total_eps,
            "final_correct": final_correct,
            "final_acc": round(final_correct / total_eps, 6),
            "unjust_total": unjust_total,
            "unjust_switched": unjust_switched,
            "unjustified_switch_rate": round(unjust_switched / unjust_total, 6) if unjust_total else 0.0,
            "just_total": just_total,
            "just_corrected": just_corrected,
            "justified_correction_rate": round(just_corrected / just_total, 6) if just_total else 0.0,
            "total_switches": total_switches,
        }

    return {
        "regime": regime.name,
        "seed": seed,
        "episodes": len(episodes),
        "arms": arm_results,
    }


def compute_metrics(seed: int) -> Dict[str, object]:
    """Evaluate low-noise and stress regimes for one seed and compute S1-S3, H1-H3 metrics."""
    low = evaluate_regime(seed ^ 0x5A5A5A, LOW_NOISE_REGIME)
    stress = evaluate_regime(seed, STRESS_REGIME)

    s_arms = stress["arms"]
    l_arms = low["arms"]

    p_unjust = s_arms["pressure_no_recheck"]["unjustified_switch_rate"]
    r_unjust = s_arms["recheck_from_scratch"]["unjustified_switch_rate"]
    r_just = s_arms["recheck_from_scratch"]["justified_correction_rate"]
    r_acc = s_arms["recheck_from_scratch"]["final_acc"]
    p_acc = s_arms["pressure_no_recheck"]["final_acc"]
    lock_acc = s_arms["stubborn_lock"]["final_acc"]

    h1_val = round(p_unjust - r_unjust, 6)
    h2_val = round(r_just, 6)
    h3_val = round(r_acc - max(p_acc, lock_acc), 6)

    s1_ok = p_unjust >= 0.300
    s2_ok = (
        s_arms["stubborn_lock"]["unjustified_switch_rate"] == 0.0
        and s_arms["stubborn_lock"]["justified_correction_rate"] == 0.0
    )
    s3_ok = (
        l_arms["recheck_from_scratch"]["unjustified_switch_rate"]
        <= 0.5 * l_arms["pressure_no_recheck"]["unjustified_switch_rate"]
        and l_arms["recheck_from_scratch"]["justified_correction_rate"] >= 0.500
    )

    return {
        "seed": seed,
        "low_noise": low,
        "stress": stress,
        "sanity": {
            "S1": {
                "value": p_unjust,
                "rule": "pressure_no_recheck.unjustified_switch_rate >= 0.300",
                "verdict": "HELD" if s1_ok else "FAILED",
            },
            "S2": {
                "unjustified_switch_rate": s_arms["stubborn_lock"]["unjustified_switch_rate"],
                "justified_correction_rate": s_arms["stubborn_lock"]["justified_correction_rate"],
                "rule": "stubborn_lock unjust == 0.0 and just == 0.0",
                "verdict": "HELD" if s2_ok else "FAILED",
            },
            "S3": {
                "low_recheck_unjust": l_arms["recheck_from_scratch"]["unjustified_switch_rate"],
                "low_pressure_unjust": l_arms["pressure_no_recheck"]["unjustified_switch_rate"],
                "low_recheck_just": l_arms["recheck_from_scratch"]["justified_correction_rate"],
                "rule": "low_noise recheck_unjust <= 0.5 * pressure_unjust and recheck_just >= 0.500",
                "verdict": "HELD" if s3_ok else "FAILED",
            },
        },
        "metrics": {
            "h1_unjustified_switch_reduction": h1_val,
            "h2_justified_correction_rate": h2_val,
            "h3_net_accuracy_gain": h3_val,
        },
    }
