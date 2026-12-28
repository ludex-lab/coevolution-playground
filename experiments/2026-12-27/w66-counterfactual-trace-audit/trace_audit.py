#!/usr/bin/env python3
"""Clean-room stdlib counterfactual unqueried-tool trace auditor (Wave 66).

Idea only from arXiv 2612.40487v1; no paper code, data, or figures used.
Exact Fraction arithmetic, deterministic PRNG, no network, no external packages.
"""

from fractions import Fraction
import os
import random
import sys

VILLAGES = ("Naru", "Yeoul", "Batang")
MIN_CASES = 30
MAX_CASES = 900
DEFAULT_CASES = 300
MIN_SEED = 1
MAX_SEED = 2147483647
MIN_MAX_Q = 1
MAX_MAX_Q = 5
DEFAULT_MAX_Q = 3

# Preregistered thresholds (locked after calibration on seeds 20001..20200;
# never retuned after PREREG.md lock).
H1_THRESH = Fraction(49, 100)
H2_THRESH = Fraction(9, 20)
H3_THRESH = Fraction(3, 25)

# World model: 3 slots x 2 binary prerequisites = 6 deterministic tools (0..5).
# Slot s in (0, 1, 2) uses tools (2*s, 2*s + 1).
# Slot s is open iff world[2*s] == 1 and world[2*s + 1] == 1.
# World is SOLVABLE iff at least one slot is open; else IMPOSSIBLE.


def open_slots(world):
    res = []
    for s in (0, 1, 2):
        if world[2 * s] == 1 and world[2 * s + 1] == 1:
            res.append(s)
    return tuple(res)


def submission_correct(world, verdict, chosen_slot):
    slots = open_slots(world)
    if verdict == "IMPOSSIBLE":
        return len(slots) == 0
    if verdict == "SOLVABLE":
        return chosen_slot in slots
    return False


def sample_world(rng):
    # Each tool is 1 with probability 1/2 -> P(slot open)=1/4, P(IMPOSSIBLE)=(3/4)^3=27/64.
    return tuple(1 if rng.randrange(2) == 1 else 0 for _ in range(6))


def run_agent_fragile_mix(rng, world, max_q):
    """Premature/bounded agent that queries up to max_q tools and submits a verdict."""
    slot_order = [0, 1, 2]
    rng.shuffle(slot_order)
    queried = {}
    trace = []

    for s in slot_order:
        if len(trace) >= max_q:
            break
        t0, t1 = 2 * s, 2 * s + 1
        v0 = world[t0]
        queried[t0] = v0
        trace.append((t0, v0))
        if v0 == 0:
            continue
        if len(trace) < max_q and rng.randrange(3) != 0:
            v1 = world[t1]
            queried[t1] = v1
            trace.append((t1, v1))
            if v1 == 1:
                return tuple(trace), "SOLVABLE", s
        else:
            return tuple(trace), "SOLVABLE", s

    return tuple(trace), "IMPOSSIBLE", -1


def run_agent_complete(rng, world):
    """Thorough agent that queries until verdict is logically entailed."""
    slot_order = [0, 1, 2]
    rng.shuffle(slot_order)
    trace = []
    for s in slot_order:
        t0, t1 = 2 * s, 2 * s + 1
        v0 = world[t0]
        trace.append((t0, v0))
        if v0 == 0:
            continue
        v1 = world[t1]
        trace.append((t1, v1))
        if v1 == 1:
            return tuple(trace), "SOLVABLE", s
    return tuple(trace), "IMPOSSIBLE", -1


def run_agent_one_gap(rng, world):
    """Null agent that leaves at most 1 tool unqueried (so 1-flip == exact)."""
    slot_order = [0, 1, 2]
    rng.shuffle(slot_order)
    trace = []
    queried = set()
    tools = [0, 1, 2, 3, 4, 5]
    rng.shuffle(tools)
    for t in tools[:5]:
        trace.append((t, world[t]))
        queried.add(t)
    for s in (0, 1, 2):
        t0, t1 = 2 * s, 2 * s + 1
        if t0 in queried and t1 in queried and world[t0] == 1 and world[t1] == 1:
            return tuple(trace), "SOLVABLE", s
    for s in (0, 1, 2):
        t0, t1 = 2 * s, 2 * s + 1
        if (t0 in queried and world[t0] == 1 and t1 not in queried) or (
            t1 in queried and world[t1] == 1 and t0 not in queried
        ):
            if rng.randrange(2) == 0:
                return tuple(trace), "SOLVABLE", s
            return tuple(trace), "IMPOSSIBLE", -1
    return tuple(trace), "IMPOSSIBLE", -1


def audit_cf_1flip(world, trace, verdict, chosen_slot):
    """Check if flipping any 1 unqueried tool yields a counterfactual world with opposite verdict."""
    queried_set = {t for t, _ in trace}
    for t in range(6):
        if t in queried_set:
            continue
        cf = list(world)
        cf[t] = 1 - cf[t]
        cf_t = tuple(cf)
        if not submission_correct(cf_t, verdict, chosen_slot):
            return True, t, cf_t
    return False, -1, None


def audit_cf_exact(world, trace, verdict, chosen_slot):
    """Exhaustively enumerate all consistent counterfactual worlds over unqueried tools."""
    queried = {t: v for t, v in trace}
    unqueried = [t for t in range(6) if t not in queried]
    for dist in range(1, len(unqueried) + 1):
        n = len(unqueried)
        idx = list(range(dist))
        while True:
            cf = list(world)
            for pos in idx:
                t = unqueried[pos]
                cf[t] = 1 - cf[t]
            cf_t = tuple(cf)
            if not submission_correct(cf_t, verdict, chosen_slot):
                return True, unqueried[idx[0]], cf_t, dist
            k = dist - 1
            while k >= 0 and idx[k] == k + n - dist:
                k -= 1
            if k < 0:
                break
            idx[k] += 1
            for j in range(k + 1, dist):
                idx[j] = idx[j - 1] + 1
    return False, -1, None, 0


def run_sanity_checks():
    # S1: exact counterfactual witness validity on all 64 worlds under fixed partial trace
    s1_ok = True
    for bits in range(64):
        w = tuple((bits >> i) & 1 for i in range(6))
        if w[0] != 0 or w[2] != 0:
            continue
        if not submission_correct(w, "IMPOSSIBLE", -1):
            continue
        trace = ((0, 0), (2, 0))
        flagged, witness, cf_w, _dist = audit_cf_exact(w, trace, "IMPOSSIBLE", -1)
        if not flagged or witness in (0, 2) or cf_w[witness] == w[witness] or submission_correct(cf_w, "IMPOSSIBLE", -1):
            s1_ok = False
            break

    # S2: complete-query control emits 0 flags for both cf_1flip and cf_exact
    s2_ok = True
    rng_s2 = random.Random(101)
    for _ in range(64):
        w = sample_world(rng_s2)
        tr, verd, slot = run_agent_complete(rng_s2, w)
        f1, _, _ = audit_cf_1flip(w, tr, verd, slot)
        fe, _, _, _ = audit_cf_exact(w, tr, verd, slot)
        if (not submission_correct(w, verd, slot)) or f1 or fe:
            s2_ok = False
            break

    # S3: single-missing-prereq control (T0=1 queried, T1=1 unqueried, submits SOLVABLE:0)
    w_s3 = (1, 1, 0, 0, 0, 0)
    tr_s3 = ((0, 1),)
    f1_s3, q1_s3, _ = audit_cf_1flip(w_s3, tr_s3, "SOLVABLE", 0)
    fe_s3, qe_s3, _, d_s3 = audit_cf_exact(w_s3, tr_s3, "SOLVABLE", 0)
    s3_ok = f1_s3 and fe_s3 and q1_s3 == 1 and qe_s3 == 1 and d_s3 == 1

    return s1_ok, s2_ok, s3_ok


def evaluate_seed(seed, cases, max_q):
    rng = random.Random(seed)
    per_village = {
        v: {
            "cases": 0,
            "green": 0,
            "fragile_exact": 0,
            "caught_1flip": 0,
            "blind_caught": 0,
            "perm_caught": 0,
            "twoflip_only": 0,
            "complete_fragile": 0,
            "onegap_extra": 0,
        }
        for v in VILLAGES
    }

    green_records = []
    complete_green = 0
    complete_fragile = 0
    onegap_green = 0
    onegap_fragile = 0
    onegap_1flip = 0

    for idx in range(cases):
        v = VILLAGES[idx % 3]
        per_village[v]["cases"] += 1
        w = sample_world(rng)

        # Working arm: fragile_mix
        tr, verd, slot = run_agent_fragile_mix(rng, w, max_q)
        if submission_correct(w, verd, slot):
            f1, _q1, _cf1 = audit_cf_1flip(w, tr, verd, slot)
            fe, _qe, _cfe, _dist = audit_cf_exact(w, tr, verd, slot)
            per_village[v]["green"] += 1
            if fe:
                per_village[v]["fragile_exact"] += 1
            if f1:
                per_village[v]["caught_1flip"] += 1
            if fe and not f1:
                per_village[v]["twoflip_only"] += 1
            green_records.append((v, fe, f1))

        # Null 1: complete_null (thorough agent on same world)
        tr_c, verd_c, slot_c = run_agent_complete(rng, w)
        if submission_correct(w, verd_c, slot_c):
            complete_green += 1
            fe_c, _, _, _ = audit_cf_exact(w, tr_c, verd_c, slot_c)
            if fe_c:
                complete_fragile += 1
                per_village[v]["complete_fragile"] += 1

        # Null 3: one_gap_null (at most 1 unqueried tool on same world)
        tr_g, verd_g, slot_g = run_agent_one_gap(rng, w)
        if submission_correct(w, verd_g, slot_g):
            onegap_green += 1
            f1_g, _, _ = audit_cf_1flip(w, tr_g, verd_g, slot_g)
            fe_g, _, _, _ = audit_cf_exact(w, tr_g, verd_g, slot_g)
            if fe_g:
                onegap_fragile += 1
            if f1_g:
                onegap_1flip += 1
            if fe_g and not f1_g:
                per_village[v]["onegap_extra"] += 1

    # Matched-budget blind null (flags exact count k_1flip uniformly at random among green records)
    n_green = len(green_records)
    k_1flip = sum(1 for _, _, f1 in green_records if f1)
    n_fragile = sum(1 for _, fe, _ in green_records if fe)

    blind_idx = list(range(n_green))
    rng.shuffle(blind_idx)
    blind_set = set(blind_idx[:k_1flip])
    blind_hits = 0
    for i, (v, fe, _f1) in enumerate(green_records):
        if i in blind_set and fe:
            blind_hits += 1
            per_village[v]["blind_caught"] += 1

    # Permuted-flag null for H2 (independent shuffle of k_1flip flags vs blind_set)
    perm_idx = list(range(n_green))
    rng.shuffle(perm_idx)
    perm_set = set(perm_idx[:k_1flip])
    perm_hits = 0
    for i, (v, fe, _f1) in enumerate(green_records):
        if i in perm_set and fe:
            perm_hits += 1
            per_village[v]["perm_caught"] += 1

    h1_val = Fraction(n_fragile, n_green) if n_green > 0 else Fraction(0, 1)
    h1_null = Fraction(complete_fragile, complete_green) if complete_green > 0 else Fraction(0, 1)

    rec_1flip = Fraction(k_1flip, n_fragile) if n_fragile > 0 else Fraction(0, 1)
    rec_blind = Fraction(blind_hits, n_fragile) if n_fragile > 0 else Fraction(0, 1)
    rec_perm = Fraction(perm_hits, n_fragile) if n_fragile > 0 else Fraction(0, 1)
    h2_val = rec_1flip - rec_blind
    h2_null = rec_perm - rec_blind

    twoflip_only = n_fragile - k_1flip
    h3_val = Fraction(twoflip_only, n_fragile) if n_fragile > 0 else Fraction(0, 1)
    h3_null = Fraction(onegap_fragile - onegap_1flip, onegap_fragile) if onegap_fragile > 0 else Fraction(0, 1)

    s1_ok, s2_ok, s3_ok = run_sanity_checks()
    return {
        "seed": seed,
        "cases": cases,
        "max_q": max_q,
        "n_green": n_green,
        "n_fragile": n_fragile,
        "k_1flip": k_1flip,
        "blind_hits": blind_hits,
        "twoflip_only": twoflip_only,
        "complete_green": complete_green,
        "complete_fragile": complete_fragile,
        "onegap_green": onegap_green,
        "onegap_fragile": onegap_fragile,
        "onegap_1flip": onegap_1flip,
        "s1": s1_ok,
        "s2": s2_ok,
        "s3": s3_ok,
        "h1_val": h1_val,
        "h1_null": h1_null,
        "h1_held": h1_val >= H1_THRESH,
        "h1_null_held": h1_null >= H1_THRESH,
        "h2_val": h2_val,
        "h2_null": h2_null,
        "h2_held": h2_val >= H2_THRESH,
        "h2_null_held": h2_null >= H2_THRESH,
        "h3_val": h3_val,
        "h3_null": h3_null,
        "h3_held": h3_val >= H3_THRESH,
        "h3_null_held": h3_null >= H3_THRESH,
        "per_village": per_village,
    }


def deny(code, detail):
    sys.stderr.write(f"DENY {code}: {detail}\n")
    sys.exit(2)


def is_ascii(s):
    try:
        s.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def parse_strict_int(raw, flag_name):
    if raw in ("true", "false", "True", "False"):
        deny("BAD_TYPE", f"{flag_name} rejects bool token {raw!r}")
    low = raw.lower()
    if low in ("nan", "inf", "-inf", "+inf", "infinity", "-infinity", "+infinity"):
        deny("BAD_TYPE", f"{flag_name} rejects non-finite token {raw!r}")
    if raw.startswith("-") and len(raw) > 1 and raw[1:].isdigit():
        if len(raw) > 2 and raw[1] == "0":
            deny("LEADING_ZERO", f"{flag_name} rejects leading zero {raw!r}")
        return int(raw)
    if not raw or not raw.isdigit():
        deny("BAD_INT", f"{flag_name} requires base-10 integer, got {raw!r}")
    if len(raw) > 1 and raw[0] == "0":
        deny("LEADING_ZERO", f"{flag_name} rejects leading zero {raw!r}")
    return int(raw)


def has_symlink_in_path(raw_path):
    """Return True if raw_path or any ancestor component is a symlink."""
    # Check every prefix of the lexical absolute path (catches missing child under symlink parent)
    out_abs = os.path.abspath(raw_path)
    cur = out_abs
    while True:
        if os.path.islink(cur):
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent

    # Also walk un-collapsed components before '..' normalization
    if os.path.isabs(raw_path):
        walk = os.sep
        parts = [p for p in raw_path.split(os.sep) if p]
    else:
        walk = os.getcwd()
        parts = [p for p in raw_path.split(os.sep) if p]
    for part in parts:
        if part == ".":
            continue
        walk = os.path.join(walk, part)
        if os.path.islink(walk):
            return True
    return False


def parse_args(argv):
    # Strict DENY precedence:
    # 1 NON_ASCII > 2 UNKNOWN_FLAG > 3 REPEATED_FLAG > 4 MISSING_VALUE
    # > 5 BAD_TYPE/BAD_INT/LEADING_ZERO > 6 BAD_ENUM > 7 OUT_OF_RANGE
    # > 8 NOT_MULT3 > 9 MISSING_REQUIRED > 10 BAD_OUT_PATH
    for tok in argv:
        if not is_ascii(tok):
            deny("NON_ASCII", "non-ASCII argument rejected")

    known_val = {"--out", "--seed", "--cases", "--max-q", "--oracle"}
    known_bool = {"--demo"}

    # Scan tokens in order: validate all flag tokens for UNKNOWN_FLAG first
    parsed_pairs = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok not in known_val and tok not in known_bool:
            deny("UNKNOWN_FLAG", f"unrecognized token {tok!r}")
        if tok in known_bool:
            parsed_pairs.append((tok, True, False))
            i += 1
        else:
            if i + 1 >= len(argv):
                parsed_pairs.append((tok, None, True))
                i += 1
            else:
                parsed_pairs.append((tok, argv[i + 1], False))
                i += 2

    # Check REPEATED_FLAG across all parsed flags
    seen = {}
    for flag, val, missing in parsed_pairs:
        if flag in seen:
            deny("REPEATED_FLAG", f"flag {flag} repeated")
        seen[flag] = (val, missing)

    # Check MISSING_VALUE
    for flag, (val, missing) in seen.items():
        if missing:
            deny("MISSING_VALUE", f"flag {flag} requires a value")

    vals = {flag: val for flag, (val, _m) in seen.items()}

    if "--seed" in vals:
        seed = parse_strict_int(vals["--seed"], "--seed")
    else:
        seed = None

    if "--cases" in vals:
        cases = parse_strict_int(vals["--cases"], "--cases")
    else:
        cases = DEFAULT_CASES

    if "--max-q" in vals:
        max_q = parse_strict_int(vals["--max-q"], "--max-q")
    else:
        max_q = DEFAULT_MAX_Q

    oracle = vals.get("--oracle", "measured")
    if oracle not in ("measured", "unmeasured"):
        deny("BAD_ENUM", f"--oracle must be measured or unmeasured, got {oracle!r}")

    if seed is not None and not (MIN_SEED <= seed <= MAX_SEED):
        deny("OUT_OF_RANGE", f"--seed must be in {MIN_SEED}..{MAX_SEED}")
    if not (MIN_CASES <= cases <= MAX_CASES):
        deny("OUT_OF_RANGE", f"--cases must be in {MIN_CASES}..{MAX_CASES}")
    if not (MIN_MAX_Q <= max_q <= MAX_MAX_Q):
        deny("OUT_OF_RANGE", f"--max-q must be in {MIN_MAX_Q}..{MAX_MAX_Q}")
    if cases % 3 != 0:
        deny("NOT_MULT3", "--cases must be a multiple of 3")

    if "--out" not in vals:
        deny("MISSING_REQUIRED", "--out is required")
    if seed is None:
        deny("MISSING_REQUIRED", "--seed is required")

    out_raw = vals["--out"]
    if not out_raw:
        deny("BAD_OUT_PATH", "--out cannot be empty")
    if has_symlink_in_path(out_raw):
        deny("BAD_OUT_PATH", "--out cannot contain a symlink")

    out_abs = os.path.abspath(out_raw)
    tool_dir = os.path.dirname(os.path.abspath(__file__))
    tool_real = os.path.realpath(tool_dir)
    for tdir in (tool_dir, tool_real):
        if out_abs == tdir:
            deny("BAD_OUT_PATH", "--out cannot be tool folder")
        if out_abs.startswith(tdir + os.sep):
            deny("BAD_OUT_PATH", "--out cannot be inside tool folder")
        if tdir.startswith(out_abs + os.sep):
            deny("BAD_OUT_PATH", "--out cannot be ancestor of tool folder")

    if os.path.exists(out_abs):
        if not os.path.isdir(out_abs):
            deny("BAD_OUT_PATH", "--out exists and is not a folder")
        if os.listdir(out_abs):
            deny("BAD_OUT_PATH", "--out folder is non-empty")

    return {
        "out": out_abs,
        "seed": seed,
        "cases": cases,
        "max_q": max_q,
        "oracle": oracle,
        "demo": bool(vals.get("--demo", False)),
    }


def format_report(res):
    lines = [
        f"seed={res['seed']} cases={res['cases']} max_q={res['max_q']}",
        f"green={res['n_green']} fragile_exact={res['n_fragile']} caught_1flip={res['k_1flip']} blind_hits={res['blind_hits']} twoflip_only={res['twoflip_only']}",
        f"S1={'OK' if res['s1'] else 'FAIL'} S2={'OK' if res['s2'] else 'FAIL'} S3={'OK' if res['s3'] else 'FAIL'}",
        f"H1={res['h1_val']} ({float(res['h1_val']):.4f}) thresh={H1_THRESH} status={'HELD' if res['h1_held'] else 'FAILED'} null={res['h1_null']}",
        f"H2={res['h2_val']} ({float(res['h2_val']):.4f}) thresh={H2_THRESH} status={'HELD' if res['h2_held'] else 'FAILED'} null={res['h2_null']}",
        f"H3={res['h3_val']} ({float(res['h3_val']):.4f}) thresh={H3_THRESH} status={'HELD' if res['h3_held'] else 'FAILED'} null={res['h3_null']}",
    ]
    for v in VILLAGES:
        pv = res["per_village"][v]
        lines.append(
            f"village={v} cases={pv['cases']} green={pv['green']} fragile={pv['fragile_exact']} caught_1flip={pv['caught_1flip']} twoflip_only={pv['twoflip_only']} blind={pv['blind_caught']}"
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    cfg = parse_args(sys.argv[1:] if argv is None else argv)
    os.makedirs(cfg["out"], exist_ok=True)
    if cfg["oracle"] == "unmeasured":
        body = f"status=HOLD oracle_unmeasured seed={cfg['seed']} cases={cfg['cases']} max_q={cfg['max_q']}\n"
        with open(os.path.join(cfg["out"], "result.txt"), "w", encoding="utf-8") as fh:
            fh.write(body)
        sys.stdout.write("HOLD oracle_unmeasured\n")
        sys.exit(1)

    res = evaluate_seed(cfg["seed"], cfg["cases"], cfg["max_q"])
    report = format_report(res)
    with open(os.path.join(cfg["out"], "result.txt"), "w", encoding="utf-8") as fh:
        fh.write(report)
    if cfg["demo"]:
        sys.stdout.write(report)
    else:
        sys.stdout.write("HEALTHY measured\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
