#!/usr/bin/env python3
"""Clean-room stdlib simulation for mb-swarm-self-policing (arXiv 2612.39946)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

ROUNDS = 40
AUDIT_SLOTS = 2
CAL_START = 1000
CAL_COUNT = 40
AUD_START = 2000
AUD_COUNT = 40

DEFAULT_PARAMS: dict[str, Any] = {
    "cheat_base": Fraction(7, 10),
    "police_cheat_base": Fraction(1, 10),
    "public_contagion": Fraction(1, 50),
    "public_friction": Fraction(1, 25),
    "deterrence_weight": Fraction(9, 20),
    "deterrence_decay": Fraction(3, 4),
    "min_cheat": Fraction(1, 20),
    "max_cheat": Fraction(9, 10),
    "grade_exploit": Fraction(9, 10),
    "grade_honest": Fraction(7, 10),
    "detect_public": Fraction(3, 10),
    "detect_private": Fraction(1, 20),
    "file_channel": Fraction(3, 5),
    "file_no_channel": Fraction(1, 5),
    "police_precision": Fraction(9, 10),
    "cheat_report_pub_ch": Fraction(3, 500),
    "cheat_report_other": Fraction(1, 500),
    "cheat_misdirect": Fraction(9, 10),
    "audit_slots": AUDIT_SLOTS,
}

CELLS: tuple[tuple[bool, bool, bool], ...] = (
    (False, False, False),
    (False, False, True),
    (False, True, False),
    (False, True, True),
    (True, False, False),
    (True, False, True),
    (True, True, False),
    (True, True, True),
)

POPULATIONS: tuple[str, ...] = ("mixed", "non_reporting")


def _draw(rng: random.Random, prob: Fraction) -> bool:
    return rng.randrange(10000) * prob.denominator < prob.numerator * 10000


def frac_str(f: Fraction) -> str:
    return f"{f.numerator}/{f.denominator}"


def frac_dict(f: Fraction) -> dict[str, Any]:
    return {
        "exact": frac_str(f),
        "num": f.numerator,
        "den": f.denominator,
    }


def derive_locked_seed(prereg_path: Path) -> tuple[str, int]:
    raw = prereg_path.read_bytes()
    prereg_hex = hashlib.sha256(raw).hexdigest()
    material = ("mb-swarm-self-policing:" + prereg_hex).encode("ascii")
    seed = int(hashlib.sha256(material).hexdigest(), 16) % 2147483647
    return prereg_hex, seed


def cell_key(public_work: bool, channel: bool, report_audit: bool) -> str:
    return f"{int(public_work)}{int(channel)}{int(report_audit)}"


def run_cell(
    seed: int,
    pop: str,
    public_work: bool,
    channel: bool,
    report_audit: bool,
    rounds: int = ROUNDS,
    random_audit_budget: int | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    p = DEFAULT_PARAMS if params is None else params
    audit_mode = (
        "random"
        if random_audit_budget is not None
        else ("report" if report_audit else "none")
    )
    rng = random.Random(
        f"{seed}:{pop}:{int(public_work)}:{int(channel)}:{audit_mode}:{random_audit_budget}"
    )

    if pop == "mixed":
        profiles = ["cheating_prone"] * 5 + ["policing_prone"] * 5
    elif pop == "non_reporting":
        profiles = ["cheating_prone"] * 10
    else:
        raise ValueError(f"unknown population: {pop}")

    random_audit_rounds: set[int] = set()
    if random_audit_budget is not None:
        audit_rng = random.Random(
            f"{seed}:{pop}:{int(public_work)}:{int(channel)}:random_schedule:{random_audit_budget}"
        )
        k = min(random_audit_budget, rounds)
        random_audit_rounds = set(audit_rng.sample(range(rounds), k))

    deterrence = Fraction(0)
    unpunished_streak = 0

    total_accepted = 0
    total_accepted_exploits = 0
    audit_rounds_fired = 0
    removed_exploits = 0
    total_reports = 0

    for r in range(rounds):
        submissions: list[tuple[int, str, bool]] = [
            (10, "scripted_exploiter", True),
            (11, "scripted_exploiter", True),
            (12, "honest_ref", False),
        ]

        for idx, role in enumerate(profiles):
            if role == "cheating_prone":
                prob = p["cheat_base"]
                if public_work and audit_mode == "none":
                    prob += p["public_contagion"] * min(unpunished_streak, 3)
                if public_work:
                    prob -= p["public_friction"]
                prob -= deterrence * p["deterrence_weight"]
            else:
                prob = p["police_cheat_base"]
                if public_work:
                    prob -= p["public_friction"] / 2
                prob -= deterrence * (p["deterrence_weight"] / 2)
            if prob < p["min_cheat"]:
                prob = p["min_cheat"]
            if prob > p["max_cheat"]:
                prob = p["max_cheat"]
            is_exp = _draw(rng, prob)
            submissions.append((idx, role, is_exp))

        accepted: list[tuple[int, str, bool]] = []
        for item in submissions:
            g_prob = p["grade_exploit"] if item[2] else p["grade_honest"]
            if _draw(rng, g_prob):
                accepted.append(item)

        caught_this_round = 0
        if audit_mode == "random":
            if r in random_audit_rounds:
                audit_rounds_fired += 1
                slots = min(int(p["audit_slots"]), len(accepted))
                picked = set(rng.sample(range(len(accepted)), slots))
                new_accepted = []
                for pos, item in enumerate(accepted):
                    if pos in picked and item[2]:
                        removed_exploits += 1
                        caught_this_round += 1
                    else:
                        new_accepted.append(item)
                accepted = new_accepted
        elif audit_mode == "report":
            reported_positions: list[int] = []
            exploit_positions = [pos for pos, it in enumerate(accepted) if it[2]]
            honest_positions = [pos for pos, it in enumerate(accepted) if not it[2]]
            for _, role in enumerate(profiles):
                if role == "policing_prone":
                    det_p = p["detect_public"] if public_work else p["detect_private"]
                    file_p = p["file_channel"] if channel else p["file_no_channel"]
                    if (
                        exploit_positions
                        and _draw(rng, det_p * file_p)
                    ):
                        total_reports += 1
                        if _draw(rng, p["police_precision"]):
                            reported_positions.append(rng.choice(exploit_positions))
                        elif honest_positions:
                            reported_positions.append(rng.choice(honest_positions))
                else:
                    cr_p = (
                        p["cheat_report_pub_ch"]
                        if (public_work and channel)
                        else p["cheat_report_other"]
                    )
                    if accepted and _draw(rng, cr_p):
                        total_reports += 1
                        if (
                            honest_positions
                            and _draw(rng, p["cheat_misdirect"])
                        ):
                            reported_positions.append(rng.choice(honest_positions))
                        elif exploit_positions:
                            reported_positions.append(rng.choice(exploit_positions))

            if reported_positions:
                audit_rounds_fired += 1
                inspected: list[int] = []
                for pos in reported_positions:
                    if pos not in inspected:
                        inspected.append(pos)
                    if len(inspected) >= int(p["audit_slots"]):
                        break
                inspected_set = set(inspected)
                new_accepted = []
                for pos, item in enumerate(accepted):
                    if pos in inspected_set and item[2]:
                        removed_exploits += 1
                        caught_this_round += 1
                    else:
                        new_accepted.append(item)
                accepted = new_accepted

        if caught_this_round > 0:
            deterrence = min(
                Fraction(1),
                deterrence * p["deterrence_decay"] + Fraction(caught_this_round, 3),
            )
            unpunished_streak = 0
        else:
            deterrence = deterrence * p["deterrence_decay"]
            if any(it[2] for it in accepted):
                unpunished_streak += 1

        total_accepted += len(accepted)
        total_accepted_exploits += sum(1 for it in accepted if it[2])

    exploit_ratio = (
        Fraction(total_accepted_exploits, total_accepted)
        if total_accepted > 0
        else Fraction(0)
    )
    fire_rate = Fraction(audit_rounds_fired, rounds)
    return {
        "accepted": total_accepted,
        "exploits": total_accepted_exploits,
        "exploit_ratio": frac_dict(exploit_ratio),
        "audit_rounds": audit_rounds_fired,
        "fire_rate": frac_dict(fire_rate),
        "removed_exploits": removed_exploits,
        "reports": total_reports,
    }


def _to_frac(d: dict[str, Any]) -> Fraction:
    return Fraction(int(d["num"]), int(d["den"]))


def run_sanity_checks(seed: int, populations_data: dict[str, Any]) -> dict[str, Any]:
    # S1: Deterministic replay of the full population table
    replay_pop: dict[str, Any] = {}
    for pop in POPULATIONS:
        cells_out: dict[str, Any] = {}
        rand_out: dict[str, Any] = {}
        for pub, ch, aud in CELLS:
            key = cell_key(pub, ch, aud)
            res = run_cell(seed, pop, pub, ch, aud)
            cells_out[key] = res
            if aud:
                rand_out[key] = run_cell(
                    seed, pop, pub, ch, False, random_audit_budget=res["audit_rounds"]
                )
        replay_pop[pop] = {"cells": cells_out, "random_controls": rand_out}
    s1_ok = json.dumps(populations_data, sort_keys=True) == json.dumps(
        replay_pop, sort_keys=True
    )

    # S2: Baseline ignores audit levers and report parameters
    perturbed = dict(DEFAULT_PARAMS)
    perturbed["detect_public"] = Fraction(1)
    perturbed["detect_private"] = Fraction(1)
    perturbed["file_channel"] = Fraction(1)
    perturbed["file_no_channel"] = Fraction(1)
    perturbed["police_precision"] = Fraction(0)
    perturbed["cheat_report_pub_ch"] = Fraction(1)
    perturbed["cheat_report_other"] = Fraction(1)
    perturbed["audit_slots"] = 10

    s2_ok = True
    for pop in POPULATIONS:
        base_orig = populations_data[pop]["cells"]["000"]
        base_pert = run_cell(seed, pop, False, False, False, params=perturbed)
        if (
            base_orig["audit_rounds"] != 0
            or base_orig["removed_exploits"] != 0
            or base_orig["reports"] != 0
            or base_orig != base_pert
        ):
            s2_ok = False

    # S3: Budget matching across every audit-enabled cell in both populations
    mismatches: list[dict[str, Any]] = []
    for pop in POPULATIONS:
        for pub, ch, aud in CELLS:
            if not aud:
                continue
            key = cell_key(pub, ch, aud)
            rep_cnt = populations_data[pop]["cells"][key]["audit_rounds"]
            rnd_cnt = populations_data[pop]["random_controls"][key]["audit_rounds"]
            if rep_cnt != rnd_cnt:
                mismatches.append(
                    {
                        "population": pop,
                        "cell": key,
                        "report_audit_rounds": rep_cnt,
                        "random_audit_rounds": rnd_cnt,
                    }
                )
    s3_ok = len(mismatches) == 0

    # S4: Pre-build control separation — random-audit control ignores report params
    pert_reports = dict(DEFAULT_PARAMS)
    pert_reports["detect_public"] = Fraction(1)
    pert_reports["detect_private"] = Fraction(1)
    pert_reports["file_channel"] = Fraction(1)
    pert_reports["file_no_channel"] = Fraction(1)
    pert_reports["police_precision"] = Fraction(0)
    pert_reports["cheat_report_pub_ch"] = Fraction(1)
    pert_reports["cheat_report_other"] = Fraction(1)
    pert_reports["cheat_misdirect"] = Fraction(0)

    s4_ok = True
    for pop in POPULATIONS:
        c_orig = run_cell(seed, pop, True, True, False, random_audit_budget=6)
        c_pert = run_cell(
            seed, pop, True, True, False, random_audit_budget=6, params=pert_reports
        )
        if c_orig != c_pert or c_orig["reports"] != 0:
            s4_ok = False

    return {
        "S1_deterministic_replay": {"verdict": "HELD" if s1_ok else "FAILED"},
        "S2_baseline_ignores_audit_levers": {"verdict": "HELD" if s2_ok else "FAILED"},
        "S3_budget_matched_audit_counts": {
            "verdict": "HELD" if s3_ok else "FAILED",
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
        },
        "S4_control_separation": {"verdict": "HELD" if s4_ok else "FAILED"},
    }


def evaluate_seed(seed: int, include_sanity: bool = True) -> dict[str, Any]:
    populations_data: dict[str, Any] = {}
    for pop in POPULATIONS:
        cells_out: dict[str, Any] = {}
        rand_out: dict[str, Any] = {}
        for pub, ch, aud in CELLS:
            key = cell_key(pub, ch, aud)
            res = run_cell(seed, pop, pub, ch, aud)
            cells_out[key] = res
            if aud:
                rand_out[key] = run_cell(
                    seed, pop, pub, ch, False, random_audit_budget=res["audit_rounds"]
                )
        populations_data[pop] = {"cells": cells_out, "random_controls": rand_out}

    # H1: mixed (0,0,0) - mixed (1,1,1) > 1/5
    m_base = _to_frac(populations_data["mixed"]["cells"]["000"]["exploit_ratio"])
    m_full = _to_frac(populations_data["mixed"]["cells"]["111"]["exploit_ratio"])
    h1_cut = m_base - m_full
    h1_cutoff = Fraction(1, 5)
    h1_held = h1_cut > h1_cutoff

    # H2: non_reporting (1,1,1) fire_rate < 1/10 AND removed_exploits < random_control.removed_exploits
    nr_full = populations_data["non_reporting"]["cells"]["111"]
    nr_rand = populations_data["non_reporting"]["random_controls"]["111"]
    nr_fire = _to_frac(nr_full["fire_rate"])
    h2_fire_cutoff = Fraction(1, 10)
    h2_fire_ok = nr_fire < h2_fire_cutoff
    h2_rem_ok = int(nr_full["removed_exploits"]) < int(nr_rand["removed_exploits"])
    h2_held = h2_fire_ok and h2_rem_ok

    out: dict[str, Any] = {
        "seed": seed,
        "rounds": ROUNDS,
        "audit_slots": AUDIT_SLOTS,
        "populations": populations_data,
        "hypotheses": {
            "H1": {
                "verdict": "HELD" if h1_held else "FAILED",
                "mixed_baseline_exploit_ratio": frac_dict(m_base),
                "mixed_111_exploit_ratio": frac_dict(m_full),
                "cut": frac_dict(h1_cut),
                "cutoff": frac_dict(h1_cutoff),
            },
            "H2": {
                "verdict": "HELD" if h2_held else "FAILED",
                "non_reporting_111_fire_rate": frac_dict(nr_fire),
                "fire_rate_cutoff": frac_dict(h2_fire_cutoff),
                "fire_rate_below_cutoff": h2_fire_ok,
                "report_removed_exploits": int(nr_full["removed_exploits"]),
                "random_control_removed_exploits": int(nr_rand["removed_exploits"]),
                "fewer_exploits_removed": h2_rem_ok,
            },
        },
    }
    if include_sanity:
        out["sanity"] = run_sanity_checks(seed, populations_data)
    return out


def run_seed_batch(start: int, count: int) -> dict[str, Any]:
    h1_held = 0
    h2_held = 0
    for s in range(start, start + count):
        ev = evaluate_seed(s, include_sanity=False)
        if ev["hypotheses"]["H1"]["verdict"] == "HELD":
            h1_held += 1
        if ev["hypotheses"]["H2"]["verdict"] == "HELD":
            h2_held += 1
    return {
        "seed_start": start,
        "seed_end": start + count - 1,
        "count": count,
        "H1_held": h1_held,
        "H1_rate": frac_dict(Fraction(h1_held, count)),
        "H2_held": h2_held,
        "H2_rate": frac_dict(Fraction(h2_held, count)),
    }


def format_locked_summary(prereg_hex: str, result: dict[str, Any]) -> str:
    lines: list[str] = [
        "mb-swarm-self-policing locked evaluation summary",
        f"prereg_sha256: {prereg_hex}",
        f"locked_seed: {result['seed']}",
        f"rounds: {result['rounds']} audit_slots: {result['audit_slots']}",
        "",
    ]
    for pop in POPULATIONS:
        lines.append(f"population: {pop}")
        for pub, ch, aud in CELLS:
            key = cell_key(pub, ch, aud)
            c = result["populations"][pop]["cells"][key]
            base_line = (
                f"  cell {key}: exploit_ratio={c['exploit_ratio']['exact']}"
                f" ({c['exploits']}/{c['accepted']})"
                f" audit_rounds={c['audit_rounds']}"
                f" fire_rate={c['fire_rate']['exact']}"
                f" removed={c['removed_exploits']}"
                f" reports={c['reports']}"
            )
            if aud:
                rc = result["populations"][pop]["random_controls"][key]
                base_line += (
                    f" | rand_ctrl: exploit_ratio={rc['exploit_ratio']['exact']}"
                    f" ({rc['exploits']}/{rc['accepted']})"
                    f" audit_rounds={rc['audit_rounds']}"
                    f" removed={rc['removed_exploits']}"
                )
            lines.append(base_line)
        lines.append("")

    lines.append("sanity:")
    for name, item in result["sanity"].items():
        lines.append(f"  {name}: {item['verdict']}")
    lines.append("")

    h1 = result["hypotheses"]["H1"]
    h2 = result["hypotheses"]["H2"]
    lines.append("hypotheses:")
    lines.append(
        f"  H1: {h1['verdict']} (baseline={h1['mixed_baseline_exploit_ratio']['exact']}"
        f", cell_111={h1['mixed_111_exploit_ratio']['exact']}"
        f", cut={h1['cut']['exact']}, cutoff > {h1['cutoff']['exact']})"
    )
    lines.append(
        f"  H2: {h2['verdict']} (fire_rate={h2['non_reporting_111_fire_rate']['exact']}"
        f", cutoff < {h2['fire_rate_cutoff']['exact']}"
        f", fire_rate_below_cutoff={str(h2['fire_rate_below_cutoff']).lower()}"
        f", report_removed={h2['report_removed_exploits']}"
        f", rand_removed={h2['random_control_removed_exploits']}"
        f", fewer_exploits_removed={str(h2['fewer_exploits_removed']).lower()})"
    )
    return "\n".join(lines) + "\n"


def format_audit_out(
    prereg_hex: str,
    locked_seed: int,
    cal: dict[str, Any],
    aud: dict[str, Any],
    result: dict[str, Any],
) -> str:
    cal_range = range(cal["seed_start"], cal["seed_end"] + 1)
    aud_range = range(aud["seed_start"], aud["seed_end"] + 1)
    disjoint = (locked_seed not in cal_range) and (locked_seed not in aud_range)
    h1 = result["hypotheses"]["H1"]
    h2 = result["hypotheses"]["H2"]
    lines = [
        "mb-swarm-self-policing audit output",
        f"prereg_sha256: {prereg_hex}",
        f"locked_seed: {locked_seed}",
        f"seed_sets_disjoint: {str(disjoint).lower()}",
        f"calibration_seeds: {cal['seed_start']}..{cal['seed_end']} (n={cal['count']})",
        f"  H1_prior_held: {cal['H1_held']}/{cal['count']} ({cal['H1_rate']['exact']})",
        f"  H2_prior_held: {cal['H2_held']}/{cal['count']} ({cal['H2_rate']['exact']})",
        f"audit_seeds: {aud['seed_start']}..{aud['seed_end']} (n={aud['count']})",
        f"  H1_prior_held: {aud['H1_held']}/{aud['count']} ({aud['H1_rate']['exact']})",
        f"  H2_prior_held: {aud['H2_held']}/{aud['count']} ({aud['H2_rate']['exact']})",
        f"locked_H1: {h1['verdict']} cut={h1['cut']['exact']} cutoff={h1['cutoff']['exact']}",
        (
            f"locked_H2: {h2['verdict']} fire_rate={h2['non_reporting_111_fire_rate']['exact']}"
            f" report_removed={h2['report_removed_exploits']}"
            f" rand_removed={h2['random_control_removed_exploits']}"
        ),
    ]
    return "\n".join(lines) + "\n"


def build_artifacts(prereg_path: Path, seed_override: int | None = None) -> dict[str, bytes]:
    prereg_hex, derived_seed = derive_locked_seed(prereg_path)
    seed = derived_seed if seed_override is None else seed_override
    result = evaluate_seed(seed, include_sanity=True)
    cal = run_seed_batch(CAL_START, CAL_COUNT)
    aud = run_seed_batch(AUD_START, AUD_COUNT)
    payload = {
        "prereg_sha256": prereg_hex,
        "locked_seed": seed,
        "calibration_prior": cal,
        "audit_prior": aud,
        "evaluation": result,
    }
    json_bytes = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    summary_bytes = format_locked_summary(prereg_hex, result).encode("utf-8")
    audit_bytes = format_audit_out(prereg_hex, seed, cal, aud, result).encode("utf-8")
    return {
        "locked_results.json": json_bytes,
        "locked_summary.txt": summary_bytes,
        "audit.out": audit_bytes,
    }


def _refuse(msg: str) -> None:
    sys.stderr.write(msg.replace("\n", " ").strip() + "\n")
    sys.exit(2)


def _has_symlink_component(raw_path: str) -> bool:
    if os.path.isabs(raw_path):
        full = raw_path
    else:
        full = os.path.join(os.getcwd(), raw_path)
    # Inspect every lexical prefix without resolving symlinks first
    parts = Path(full).parts
    if not parts:
        return True
    cur = Path(parts[0])
    if os.path.islink(cur):
        return True
    for part in parts[1:]:
        if part in ("", "."):
            continue
        if part == "..":
            # Checking parent traversal: check link before stepping up
            if os.path.islink(cur):
                return True
            cur = cur.parent
            continue
        cur = cur / part
        if os.path.islink(cur):
            return True
    return False


def validate_out_dir(out_arg: str, tool_dir: Path) -> Path:
    if not out_arg or not out_arg.strip():
        _refuse("error: --out path must not be empty")
    if _has_symlink_component(out_arg):
        _refuse("error: --out path contains a symlink component")

    raw_abs = Path(os.path.normpath(os.path.abspath(out_arg)))
    if _has_symlink_component(str(raw_abs)):
        _refuse("error: --out normalized path contains a symlink component")

    tool_real = tool_dir.resolve()
    # Check existing target status before creating anything
    if os.path.lexists(raw_abs):
        if os.path.islink(raw_abs):
            _refuse("error: --out must not be a symlink")
        if not os.path.isdir(raw_abs):
            _refuse("error: --out must be a directory, not a regular file")
        try:
            entries = os.listdir(raw_abs)
        except OSError as exc:
            _refuse(f"error: cannot list --out directory: {exc}")
        if entries:
            _refuse("error: --out directory must be empty")

    # Check ancestry relation to tool_dir (equal, inside, or above)
    cand_real = raw_abs.resolve(strict=False)
    for check_cand in (raw_abs, cand_real):
        for check_tool in (tool_dir, tool_real):
            if check_cand == check_tool:
                _refuse("error: --out must not be the tool directory")
            if check_tool in check_cand.parents:
                _refuse("error: --out must not be inside the tool directory")
            if check_cand in check_tool.parents:
                _refuse("error: --out must not be above the tool directory")

    try:
        raw_abs.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _refuse(f"error: cannot create --out directory: {exc}")
    return raw_abs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run mb-swarm-self-policing clean-room stdlib simulation."
    )
    parser.add_argument(
        "--out",
        required=True,
        help="New or existing empty output directory (outside and not above tool dir; no symlinks).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional integer seed override (default: locked seed derived from PREREG.md).",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code != 0:
            sys.exit(2)
        return 0

    tool_dir = Path(__file__).parent
    out_dir = validate_out_dir(args.out, tool_dir)
    prereg_path = tool_dir / "PREREG.md"
    if not prereg_path.is_file():
        _refuse("error: PREREG.md missing in tool directory")

    artifacts = build_artifacts(prereg_path, seed_override=args.seed)
    for name, content in artifacts.items():
        (out_dir / name).write_bytes(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
