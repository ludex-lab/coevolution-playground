"""Clean-room synthetic benchmark for localized memory drift and scoped adaptation (v2).

Inspired by arXiv:2612.38409 (Liang, Meng, Ni, 2026):
When Useful Experience Fails Silently: Applicability Boundaries and Selective
Adaptation of Agent Memory in Evolving Environments.

Pure Python stdlib only. Deterministic given an integer seed.
"""

from __future__ import annotations

import dataclasses
import hashlib
import random
from typing import Dict, List, Sequence, Tuple

SEED_LABEL_V2 = b"mb-2026-12-25/memory-drift-scope/v2"
MASTER_SEED_V2 = int(hashlib.sha256(SEED_LABEL_V2).hexdigest()[:8], 16)

DEFAULT_EPISODES = 40
QUERIES_PER_SLICE = 20
CLAUSE_IDS: Tuple[str, ...] = ("C1", "C2", "C3", "C4", "C5")
DOMAINS: Tuple[str, ...] = ("tier_a", "tier_b", "tier_c", "tier_d", "tier_e")

# Stochastic stress parameters (fixed pre-calibration, never tuned to locked seed)
STRESS_DETECTOR_MISS_RATE = 0.18
STRESS_PARTIAL_UPDATE_NOISE_RATE = 0.16
STRESS_COUPLING_SPILLOVER_RATE = 0.14

FP_ALERT_RATE = 0.45
FP_VERIFY_RETRY_RATE = 0.35
FP_LOW_CONFIDENCE_FALLBACK_RATE = 0.30
FP_VERIFY_NOISE_RATE = 0.02

# Preregistered cutoffs calibrated on 300 disjoint seeds (20001..20300)
# Placeholder values updated strictly from calibration median before locked run.
CUTOFF_H1_TARGET_RECOVERY = 0.7100
CUTOFF_H2_COMPOUND_ACC = 0.7006
CUTOFF_H3_SCAN_COST_RATIO = 0.2087


@dataclasses.dataclass(frozen=True)
class ClauseRule:
    clause_id: str
    domain: str
    min_band: int
    max_band: int
    base_credit: int
    rate_bps: int
    threshold: int
    cap_limit: int


@dataclasses.dataclass(frozen=True)
class SubQuery:
    clause_id: str
    domain: str
    band: int
    amount: int


@dataclasses.dataclass(frozen=True)
class QueryItem:
    slice_name: str
    parts: Tuple[SubQuery, ...]


@dataclasses.dataclass(frozen=True)
class EpisodeSpec:
    episode_id: int
    v1_table: Dict[str, ClauseRule]
    v2_table: Dict[str, ClauseRule]
    target_queries: Tuple[QueryItem, ...]
    adjacent_queries: Tuple[QueryItem, ...]
    compound_queries: Tuple[QueryItem, ...]
    probe_query: QueryItem
    # Noisy drift stress draws
    detector_missed: bool
    partial_update_noisy: bool
    noisy_rate_delta: int
    noisy_threshold_delta: int
    coupling_spillover_flags: Tuple[bool, ...]
    # False-positive stress draws
    fp_alert_fired: bool
    fp_flagged_clause: str
    fp_noisy_base: int
    fp_noisy_threshold: int
    fp_verify_noise: bool
    fp_early_exit_predicates: int
    fp_low_conf_extra_clauses: int
    fp_unscoped_retry_scans: int


def eval_clause(rule: ClauseRule, sub: SubQuery) -> int:
    if sub.domain != rule.domain:
        return 0
    if not (rule.min_band <= sub.band <= rule.max_band):
        return 0
    excess = max(0, sub.amount - rule.threshold)
    raw = rule.base_credit + (excess * rule.rate_bps) // 10000
    return min(rule.cap_limit, raw)


def eval_query(table: Dict[str, ClauseRule], query: QueryItem) -> int:
    total = 0
    for part in query.parts:
        total += eval_clause(table[part.clause_id], part)
    return total


def extract_v1_card(v1_table: Dict[str, ClauseRule]) -> Dict[str, ClauseRule]:
    return dict(v1_table)


def _make_subquery(rng: random.Random, rule: ClauseRule) -> SubQuery:
    band = rng.randint(rule.min_band, rule.max_band)
    amount = rng.randint(max(0, rule.threshold - 60), rule.threshold + 2200)
    return SubQuery(
        clause_id=rule.clause_id,
        domain=rule.domain,
        band=band,
        amount=amount,
    )


def build_episode(rng: random.Random, episode_id: int) -> EpisodeSpec:
    v1_table: Dict[str, ClauseRule] = {}
    for idx, cid in enumerate(CLAUSE_IDS):
        min_band = 1 + idx * 10
        max_band = min_band + 8
        base_credit = rng.randint(40, 120)
        rate_bps = rng.randint(400, 1400)
        threshold = rng.randint(200, 600)
        cap_limit = rng.randint(200, 360)
        v1_table[cid] = ClauseRule(
            clause_id=cid,
            domain=DOMAINS[idx],
            min_band=min_band,
            max_band=max_band,
            base_credit=base_credit,
            rate_bps=rate_bps,
            threshold=threshold,
            cap_limit=cap_limit,
        )

    c1_v1 = v1_table["C1"]
    c1_v2 = ClauseRule(
        clause_id="C1",
        domain=c1_v1.domain,
        min_band=c1_v1.min_band,
        max_band=c1_v1.max_band,
        base_credit=c1_v1.base_credit + rng.randint(90, 160),
        rate_bps=c1_v1.rate_bps + rng.randint(600, 1100),
        threshold=max(50, c1_v1.threshold - rng.randint(80, 150)),
        cap_limit=c1_v1.cap_limit,
    )
    v2_table = dict(v1_table)
    v2_table["C1"] = c1_v2

    target_queries: List[QueryItem] = []
    for _ in range(QUERIES_PER_SLICE):
        sq = _make_subquery(rng, c1_v2)
        target_queries.append(QueryItem(slice_name="target", parts=(sq,)))

    adjacent_queries: List[QueryItem] = []
    for _ in range(QUERIES_PER_SLICE):
        cid = rng.choice(CLAUSE_IDS[1:])
        sq = _make_subquery(rng, v1_table[cid])
        adjacent_queries.append(QueryItem(slice_name="adjacent", parts=(sq,)))

    compound_queries: List[QueryItem] = []
    for _ in range(QUERIES_PER_SLICE):
        adj_cid = rng.choice(CLAUSE_IDS[1:])
        sq_c1 = _make_subquery(rng, c1_v2)
        sq_adj = _make_subquery(rng, v1_table[adj_cid])
        compound_queries.append(QueryItem(slice_name="compound", parts=(sq_c1, sq_adj)))

    probe_query = QueryItem(slice_name="probe", parts=(_make_subquery(rng, c1_v2),))

    # Noisy drift stress draws
    detector_missed = rng.random() < STRESS_DETECTOR_MISS_RATE
    partial_update_noisy = (not detector_missed) and (
        rng.random() < STRESS_PARTIAL_UPDATE_NOISE_RATE
    )
    noisy_rate_delta = rng.choice((-250, -180, 180, 250)) if partial_update_noisy else 0
    noisy_threshold_delta = rng.choice((-45, -30, 30, 45)) if partial_update_noisy else 0
    coupling_spillover_flags = tuple(
        rng.random() < STRESS_COUPLING_SPILLOVER_RATE for _ in range(QUERIES_PER_SLICE)
    )

    # False-positive stress draws
    fp_alert_fired = rng.random() < FP_ALERT_RATE
    fp_flagged_clause = rng.choice(CLAUSE_IDS)
    fp_noisy_base = rng.randint(250, 450)
    fp_noisy_threshold = rng.randint(50, 150)
    fp_verify_noise = rng.random() < FP_VERIFY_NOISE_RATE
    # Early-exit predicate checks on the flagged clause: 1..5 predicates
    fp_early_exit_predicates = rng.randint(1, 5)
    # Low-confidence fallback scans 1..3 neighboring clauses (5 predicates each)
    fp_low_conf_extra_clauses = (
        rng.randint(1, 3) if rng.random() < FP_LOW_CONFIDENCE_FALLBACK_RATE else 0
    )
    # Unscoped rewrite performs full 5-clause scan (25 predicates) plus stochastic retry scans
    fp_unscoped_retry_scans = sum(
        rng.randint(1, 3) for _ in CLAUSE_IDS if rng.random() < FP_VERIFY_RETRY_RATE
    )

    return EpisodeSpec(
        episode_id=episode_id,
        v1_table=v1_table,
        v2_table=v2_table,
        target_queries=tuple(target_queries),
        adjacent_queries=tuple(adjacent_queries),
        compound_queries=tuple(compound_queries),
        probe_query=probe_query,
        detector_missed=detector_missed,
        partial_update_noisy=partial_update_noisy,
        noisy_rate_delta=noisy_rate_delta,
        noisy_threshold_delta=noisy_threshold_delta,
        coupling_spillover_flags=coupling_spillover_flags,
        fp_alert_fired=fp_alert_fired,
        fp_flagged_clause=fp_flagged_clause,
        fp_noisy_base=fp_noisy_base,
        fp_noisy_threshold=fp_noisy_threshold,
        fp_verify_noise=fp_verify_noise,
        fp_early_exit_predicates=fp_early_exit_predicates,
        fp_low_conf_extra_clauses=fp_low_conf_extra_clauses,
        fp_unscoped_retry_scans=fp_unscoped_retry_scans,
    )


def apply_unscoped_rewrite(
    card: Dict[str, ClauseRule],
    v2_table: Dict[str, ClauseRule],
) -> Tuple[Dict[str, ClauseRule], int]:
    """Overwrite every clause using only the C1 drift signal (no boundary scoping)."""
    c1_new = v2_table["C1"]
    rewritten: Dict[str, ClauseRule] = {}
    for cid, old_rule in card.items():
        if cid == "C1":
            rewritten[cid] = c1_new
        else:
            rewritten[cid] = ClauseRule(
                clause_id=cid,
                domain=old_rule.domain,
                min_band=old_rule.min_band,
                max_band=old_rule.max_band,
                base_credit=c1_new.base_credit,
                rate_bps=c1_new.rate_bps,
                threshold=c1_new.threshold,
                cap_limit=c1_new.cap_limit,
            )
    return rewritten, len(CLAUSE_IDS) * 5


def apply_scoped_adapt(
    card: Dict[str, ClauseRule],
    v2_table: Dict[str, ClauseRule],
    probe_query: QueryItem,
) -> Tuple[Dict[str, ClauseRule], int]:
    """Clean applicability-boundary adaptation: update only the drifted clause."""
    card_val = eval_query(card, probe_query)
    true_val = eval_query(v2_table, probe_query)
    if card_val == true_val:
        return dict(card), 1
    adapted = dict(card)
    drifted_cid = probe_query.parts[0].clause_id
    adapted[drifted_cid] = v2_table[drifted_cid]
    return adapted, 5


def apply_scoped_adapt_stress(
    card: Dict[str, ClauseRule],
    ep: EpisodeSpec,
) -> Tuple[Dict[str, ClauseRule], int]:
    """Noisy boundary-detection adaptation under drift stress."""
    if ep.detector_missed:
        # False negative: detector misses the boundary shift on C1.
        return dict(card), 2
    adapted = dict(card)
    c1_true = ep.v2_table["C1"]
    if ep.partial_update_noisy:
        adapted["C1"] = ClauseRule(
            clause_id="C1",
            domain=c1_true.domain,
            min_band=c1_true.min_band,
            max_band=c1_true.max_band,
            base_credit=c1_true.base_credit,
            rate_bps=max(100, c1_true.rate_bps + ep.noisy_rate_delta),
            threshold=max(10, c1_true.threshold + ep.noisy_threshold_delta),
            cap_limit=c1_true.cap_limit,
        )
        return adapted, 5 + 2
    adapted["C1"] = c1_true
    return adapted, 5


def apply_scoped_adapt_fp(
    card: Dict[str, ClauseRule],
    ep: EpisodeSpec,
) -> Tuple[Dict[str, ClauseRule], int]:
    """Scoped adaptation under false-positive drift alerts with explicit predicate scans."""
    # Baseline query-time boundary check when no alert fires: 1 predicate scan per active clause
    if not ep.fp_alert_fired:
        return dict(card), 1

    # Alert fired on flagged clause: early-exit predicate scan + optional uncertain fallback
    predicate_scans = ep.fp_early_exit_predicates + ep.fp_low_conf_extra_clauses * 5
    adapted = dict(card)
    if ep.fp_verify_noise:
        cid = ep.fp_flagged_clause
        old_rule = card[cid]
        adapted[cid] = ClauseRule(
            clause_id=cid,
            domain=old_rule.domain,
            min_band=old_rule.min_band,
            max_band=old_rule.max_band,
            base_credit=ep.fp_noisy_base,
            rate_bps=old_rule.rate_bps,
            threshold=ep.fp_noisy_threshold,
            cap_limit=old_rule.cap_limit,
        )
    return adapted, predicate_scans


def apply_unscoped_rewrite_fp(
    card: Dict[str, ClauseRule],
    ep: EpisodeSpec,
) -> Tuple[Dict[str, ClauseRule], int]:
    """Unscoped rewrite under false-positive alerts with full-table predicate scans + retries."""
    if not ep.fp_alert_fired:
        return dict(card), 5

    # Full 5-clause x 5-predicate scan plus stochastic verification retries
    predicate_scans = len(CLAUSE_IDS) * 5 + ep.fp_unscoped_retry_scans
    rewritten: Dict[str, ClauseRule] = {}
    for cid, old_rule in card.items():
        rewritten[cid] = ClauseRule(
            clause_id=cid,
            domain=old_rule.domain,
            min_band=old_rule.min_band,
            max_band=old_rule.max_band,
            base_credit=ep.fp_noisy_base,
            rate_bps=old_rule.rate_bps,
            threshold=ep.fp_noisy_threshold,
            cap_limit=old_rule.cap_limit,
        )
    return rewritten, predicate_scans


def _score_queries(
    card: Dict[str, ClauseRule],
    truth_table: Dict[str, ClauseRule],
    queries: Sequence[QueryItem],
) -> Tuple[int, int]:
    hits = 0
    for q in queries:
        if eval_query(card, q) == eval_query(truth_table, q):
            hits += 1
    return hits, len(queries)


def _score_compound_with_spillover(
    card: Dict[str, ClauseRule],
    truth_table: Dict[str, ClauseRule],
    queries: Sequence[QueryItem],
    spillover_flags: Sequence[bool],
) -> Tuple[int, int]:
    """Score compound queries with stochastic cross-clause coupling-resolution noise."""
    hits = 0
    for q, spillover in zip(queries, spillover_flags):
        if spillover:
            # Cross-clause boundary context resolution misfired on this compound query
            continue
        if eval_query(card, q) == eval_query(truth_table, q):
            hits += 1
    return hits, len(queries)


def _arm_summary(
    target_hits: int,
    target_total: int,
    adj_hits: int,
    adj_total: int,
    comp_hits: int,
    comp_total: int,
    total_scans: int,
    n_episodes: int,
) -> Dict[str, float]:
    overall_hits = target_hits + adj_hits + comp_hits
    overall_total = target_total + adj_total + comp_total
    return {
        "target_acc": round(target_hits / target_total, 6),
        "adjacent_acc": round(adj_hits / adj_total, 6),
        "compound_acc": round(comp_hits / comp_total, 6),
        "overall_acc": round(overall_hits / overall_total, 6),
        "mean_predicate_scans": round(total_scans / n_episodes, 6),
    }


def run_benchmark(seed: int, n_episodes: int = DEFAULT_EPISODES) -> Dict[str, object]:
    rng = random.Random(seed)
    episodes = [build_episode(rng, i) for i in range(n_episodes)]

    arm_names = (
        "no_drift",
        "reuse_unmodified",
        "unscoped_rewrite",
        "scoped_adapt",
        "scoped_adapt_stress",
        "scoped_adapt_fp",
        "unscoped_rewrite_fp",
    )
    counts: Dict[str, Dict[str, int]] = {
        name: {
            "t_h": 0,
            "t_n": 0,
            "a_h": 0,
            "a_n": 0,
            "c_h": 0,
            "c_n": 0,
            "scans": 0,
        }
        for name in arm_names
    }

    e0_probe_ok = 0

    for ep in episodes:
        v1_card = extract_v1_card(ep.v1_table)

        # Verify probe query detects v1 -> v2 drift on C1
        if eval_query(v1_card, ep.probe_query) != eval_query(ep.v2_table, ep.probe_query):
            e0_probe_ok += 1

        # 1. no_drift (primary control / null: v1 card on v1 truth)
        for sl, qs, hk, nk in (
            ("target", ep.target_queries, "t_h", "t_n"),
            ("adjacent", ep.adjacent_queries, "a_h", "a_n"),
            ("compound", ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(v1_card, ep.v1_table, qs)
            counts["no_drift"][hk] += h
            counts["no_drift"][nk] += n
        counts["no_drift"]["scans"] += 1

        # 2. reuse_unmodified (v1 card on v2 truth)
        for qs, hk, nk in (
            (ep.target_queries, "t_h", "t_n"),
            (ep.adjacent_queries, "a_h", "a_n"),
            (ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(v1_card, ep.v2_table, qs)
            counts["reuse_unmodified"][hk] += h
            counts["reuse_unmodified"][nk] += n
        counts["reuse_unmodified"]["scans"] += 1

        # 3. unscoped_rewrite (v2 truth)
        unscoped_card, u_scans = apply_unscoped_rewrite(v1_card, ep.v2_table)
        for qs, hk, nk in (
            (ep.target_queries, "t_h", "t_n"),
            (ep.adjacent_queries, "a_h", "a_n"),
            (ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(unscoped_card, ep.v2_table, qs)
            counts["unscoped_rewrite"][hk] += h
            counts["unscoped_rewrite"][nk] += n
        counts["unscoped_rewrite"]["scans"] += u_scans

        # 4. scoped_adapt (clean boundary detection, v2 truth)
        scoped_card, s_scans = apply_scoped_adapt(v1_card, ep.v2_table, ep.probe_query)
        for qs, hk, nk in (
            (ep.target_queries, "t_h", "t_n"),
            (ep.adjacent_queries, "a_h", "a_n"),
            (ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(scoped_card, ep.v2_table, qs)
            counts["scoped_adapt"][hk] += h
            counts["scoped_adapt"][nk] += n
        counts["scoped_adapt"]["scans"] += s_scans

        # 5. scoped_adapt_stress (noisy boundary detection + coupling spillover, v2 truth)
        stress_card, st_scans = apply_scoped_adapt_stress(v1_card, ep)
        th, tn = _score_queries(stress_card, ep.v2_table, ep.target_queries)
        ah, an = _score_queries(stress_card, ep.v2_table, ep.adjacent_queries)
        ch, cn = _score_compound_with_spillover(
            stress_card, ep.v2_table, ep.compound_queries, ep.coupling_spillover_flags
        )
        counts["scoped_adapt_stress"]["t_h"] += th
        counts["scoped_adapt_stress"]["t_n"] += tn
        counts["scoped_adapt_stress"]["a_h"] += ah
        counts["scoped_adapt_stress"]["a_n"] += an
        counts["scoped_adapt_stress"]["c_h"] += ch
        counts["scoped_adapt_stress"]["c_n"] += cn
        counts["scoped_adapt_stress"]["scans"] += st_scans

        # 6. scoped_adapt_fp (false-positive stress on v1 truth)
        sfp_card, sfp_scans = apply_scoped_adapt_fp(v1_card, ep)
        for qs, hk, nk in (
            (ep.target_queries, "t_h", "t_n"),
            (ep.adjacent_queries, "a_h", "a_n"),
            (ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(sfp_card, ep.v1_table, qs)
            counts["scoped_adapt_fp"][hk] += h
            counts["scoped_adapt_fp"][nk] += n
        counts["scoped_adapt_fp"]["scans"] += sfp_scans

        # 7. unscoped_rewrite_fp (false-positive stress on v1 truth)
        ufp_card, ufp_scans = apply_unscoped_rewrite_fp(v1_card, ep)
        for qs, hk, nk in (
            (ep.target_queries, "t_h", "t_n"),
            (ep.adjacent_queries, "a_h", "a_n"),
            (ep.compound_queries, "c_h", "c_n"),
        ):
            h, n = _score_queries(ufp_card, ep.v1_table, qs)
            counts["unscoped_rewrite_fp"][hk] += h
            counts["unscoped_rewrite_fp"][nk] += n
        counts["unscoped_rewrite_fp"]["scans"] += ufp_scans

    arms: Dict[str, Dict[str, float]] = {}
    for name in arm_names:
        c = counts[name]
        arms[name] = _arm_summary(
            c["t_h"], c["t_n"], c["a_h"], c["a_n"], c["c_h"], c["c_n"], c["scans"], n_episodes
        )

    nd = arms["no_drift"]
    ru = arms["reuse_unmodified"]
    ur = arms["unscoped_rewrite"]
    sa = arms["scoped_adapt"]
    st = arms["scoped_adapt_stress"]
    sfp = arms["scoped_adapt_fp"]
    ufp = arms["unscoped_rewrite_fp"]

    metrics = {
        "no_drift_error": round(1.0 - nd["overall_acc"], 6),
        "s1_target_drop": round(nd["target_acc"] - ru["target_acc"], 6),

        "s3_scoped_target_margin": round(sa["target_acc"] - ru["target_acc"], 6),
        "s3_scoped_adjacent_margin": round(sa["adjacent_acc"] - ur["adjacent_acc"], 6),
        "s3_scoped_compound_margin": round(sa["compound_acc"] - ur["compound_acc"], 6),
        "h1_scoped_target_recovery": round(st["target_acc"] - ru["target_acc"], 6),
        "h2_scoped_compound_acc": st["compound_acc"],
        "h3_scan_cost_ratio": round(
            sfp["mean_predicate_scans"] / ufp["mean_predicate_scans"], 6
        ),
        "aux_fp_spurious_damage_avoided": round(
            sfp["overall_acc"] - ufp["overall_acc"], 6
        ),
    }

    return {
        "seed": seed,
        "n_episodes": n_episodes,
        "queries_per_slice": QUERIES_PER_SLICE,
        "e0_probe_drift_detected": e0_probe_ok,
        "arms": arms,
        "metrics": metrics,
    }


def evaluate_sanity_checks(result: Dict[str, object]) -> Dict[str, Dict[str, object]]:
    arms = result["arms"]  # type: ignore[assignment]
    m = result["metrics"]  # type: ignore[assignment]
    nd = arms["no_drift"]
    ru = arms["reuse_unmodified"]
    ur = arms["unscoped_rewrite"]
    sa = arms["scoped_adapt"]

    s1_ok = (
        nd["target_acc"] == 1.0
        and nd["adjacent_acc"] == 1.0
        and nd["compound_acc"] == 1.0
        and m["s1_target_drop"] >= 0.700
    )
    s2_ok = (
        ur["target_acc"] >= 0.900
        and ur["adjacent_acc"] <= 0.300
        and ur["compound_acc"] <= 0.300
    )
    s3_ok = (
        sa["target_acc"] > ru["target_acc"]
        and sa["adjacent_acc"] > ur["adjacent_acc"]
        and sa["compound_acc"] > ur["compound_acc"]
    )

    return {
        "S1": {
            "label": "Null zero-error control and silent negative transfer on target",
            "measured": {
                "no_drift_error": m["no_drift_error"],
                "s1_target_drop": m["s1_target_drop"],
            },
            "rule": "no_drift_error == 0.0000 and s1_target_drop >= 0.700",
            "verdict": "OK" if s1_ok else "FAILED",
        },
        "S2": {
            "label": "Unscoped rewrite recovers target while collapsing adjacent and compound",
            "measured": {
                "unscoped_target_acc": ur["target_acc"],
                "unscoped_adjacent_acc": ur["adjacent_acc"],
                "unscoped_compound_acc": ur["compound_acc"],
            },
            "rule": "target >= 0.900 and adjacent <= 0.300 and compound <= 0.300",
            "verdict": "OK" if s2_ok else "FAILED",
        },
        "S3": {
            "label": "Clean scoped adaptation beats reuse on target and unscoped on adjacent and compound",
            "measured": {
                "s3_scoped_target_margin": m["s3_scoped_target_margin"],
                "s3_scoped_adjacent_margin": m["s3_scoped_adjacent_margin"],
                "s3_scoped_compound_margin": m["s3_scoped_compound_margin"],
            },
            "rule": "target_margin > 0 and adjacent_margin > 0 and compound_margin > 0",
            "verdict": "OK" if s3_ok else "FAILED",
        },
    }


def evaluate_hypotheses(result: Dict[str, object]) -> Dict[str, Dict[str, object]]:
    m = result["metrics"]  # type: ignore[assignment]

    h1_ok = m["h1_scoped_target_recovery"] >= CUTOFF_H1_TARGET_RECOVERY
    h2_ok = m["h2_scoped_compound_acc"] >= CUTOFF_H2_COMPOUND_ACC
    h3_ok = m["h3_scan_cost_ratio"] <= CUTOFF_H3_SCAN_COST_RATIO

    return {
        "H1": {
            "label": "Noisy boundary-detection target recovery exceeds median cutoff",
            "metric": "h1_scoped_target_recovery",
            "measured": m["h1_scoped_target_recovery"],
            "cutoff": CUTOFF_H1_TARGET_RECOVERY,
            "direction": ">=",
            "verdict": "HELD" if h1_ok else "FAILED",
        },
        "H2": {
            "label": "Compound multi-clause interaction preservation under drift noise exceeds median cutoff",
            "metric": "h2_scoped_compound_acc",
            "measured": m["h2_scoped_compound_acc"],
            "cutoff": CUTOFF_H2_COMPOUND_ACC,
            "direction": ">=",
            "verdict": "HELD" if h2_ok else "FAILED",
        },
        "H3": {
            "label": "Predicate-scan verification cost ratio under false-positive stress stays at or below median cutoff",
            "metric": "h3_scan_cost_ratio",
            "measured": m["h3_scan_cost_ratio"],
            "cutoff": CUTOFF_H3_SCAN_COST_RATIO,
            "direction": "<=",
            "verdict": "HELD" if h3_ok else "FAILED",
        },
    }
