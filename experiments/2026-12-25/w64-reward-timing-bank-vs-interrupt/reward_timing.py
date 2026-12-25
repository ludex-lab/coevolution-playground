"""W64 prototype: w64-reward-timing-bank-vs-interrupt (stdlib only, clean-room only).

Deterministic wave auto-battler comparing four upgrade-card reward-timing arms on the exact same
seeded wave stream:
  pause_now   : immediate-interrupt baseline (spend card on tick earned; 0 delay)
  bank_only   : strict wave-end banking (0 mid-wave interrupts; spend at supply station)
  bank_manual : working arm (bank cards; manually open mid-wave when banked > 0 and hp <= h_crit)
  random_open : primary timing-blind null (open banked cards mid-wave with prob 1/6, decoupled from hp)

All reported rates and ratios are exact Fractions. Runs are labelled Naru, Yeoul, Batang by index
mod 3 and printed in that fixed order, never ranked or pooled.

Usage: python3 -I -B reward_timing.py --out DIR --seed N [--runs N] [--h-crit N]
                                      [--oracle measured|unmeasured] [--demo]
--out must be a new empty folder, not this script's folder, inside it, or above it.
Writes DIR/results.out (and DIR/demo.out if --demo). Exit 0 HEALTHY, 1 HOLD, 2 DENY.
"""
import os, random, sys
from fractions import Fraction
sys.dont_write_bytecode = True

H = os.path.dirname(os.path.realpath(__file__))
WAVES = 8
TICKS = 6
START_HP = 40
START_DPS = 6
XP_STEP = 20
SPIKE_DMG = 11
SPIKE_DEN = 4
HEAL_CUT = 20
HEAL_AMT = 16
DPS_AMT = 2
NULL_NUM = 1
NULL_DEN = 6
VILLAGES = ("Naru", "Yeoul", "Batang")
RUNS_MIN, RUNS_MAX = 3, 3000
SEED_MAX = 2 ** 32 - 1
HCRIT_MIN, HCRIT_MAX = 1, START_HP - 1
DEFAULTS = {"runs": 300, "h_crit": 18, "oracle": "measured", "demo": False}

H1_BOUND = Fraction(4, 15)
H2_BOUND = Fraction(11, 100)
H3_BOUND = Fraction(127, 2000)

DENY_ORDER = ("bad_args", "non_ascii", "repeated_option", "bad_int", "bad_enum",
              "out_of_range", "missing_required", "bad_out")

class Deny(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code); self.code = code; self.detail = detail

def digits(s):
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)

def parse_int(s, name, lo, hi):
    if not digits(s) or (len(s) > 1 and s[0] == "0") or len(s) > 10:
        raise Deny("bad_int", name)
    v = int(s)
    if not lo <= v <= hi:
        raise Deny("out_of_range", name)
    return v

def parse_args(argv):
    opts = dict(DEFAULTS); opts["seed"] = None; out = None; seen = set(); errs = []
    val_keys = {"--out": "out", "--seed": "seed", "--runs": "runs", "--h-crit": "h_crit", "--oracle": "oracle"}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k.isascii():
            errs.append(("bad_args", "unknown option")); i += 1; continue
        if k == "--demo":
            if k in seen:
                errs.append(("repeated_option", k))
            seen.add(k); opts["demo"] = True; i += 1; continue
        if k not in val_keys:
            errs.append(("bad_args", "unknown option")); i += 1
            if i < len(argv) and not argv[i].startswith("--"):
                i += 1
            continue
        if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
            errs.append(("bad_args", "missing value")); i += 1; continue
        v = argv[i + 1]; i += 2
        if k in seen:
            errs.append(("repeated_option", k))
        seen.add(k)
        if not v.isascii():
            errs.append(("non_ascii", "non-ascii value")); continue
        name = val_keys[k]
        try:
            if name == "out": out = v
            elif name == "seed": opts["seed"] = parse_int(v, "seed", 0, SEED_MAX)
            elif name == "runs": opts["runs"] = parse_int(v, "runs", RUNS_MIN, RUNS_MAX)
            elif name == "h_crit": opts["h_crit"] = parse_int(v, "h-crit", HCRIT_MIN, HCRIT_MAX)
            elif name == "oracle":
                if v not in ("measured", "unmeasured"):
                    raise Deny("bad_enum", "oracle")
                opts["oracle"] = v
        except Deny as d:
            errs.append((d.code, d.detail))
    if opts["runs"] % 3 != 0:
        errs.append(("out_of_range", "runs must be a multiple of 3"))
    if out is None:
        errs.append(("missing_required", "--out is required"))
    if opts["seed"] is None:
        errs.append(("missing_required", "--seed is required"))
    if out is not None:
        real = os.path.realpath(out)
        if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep):
            errs.append(("bad_out", "--out must not be the script folder, inside it, or above it"))
        elif os.path.lexists(out) and (os.path.islink(out) or not os.path.isdir(out) or os.listdir(out)):
            errs.append(("bad_out", "--out must be a new empty folder"))
    if errs:
        code, detail = min(errs, key=lambda e: DENY_ORDER.index(e[0]))
        raise Deny(code, detail)
    return out, opts

def gen_runs(seed, n_runs):
    rng = random.Random(seed)
    runs = []
    for _ in range(n_runs):
        run = []
        for w in range(WAVES):
            wrow = []
            for _ in range(TICKS):
                base = 4 + 2 * w + rng.randrange(0, 5)
                spike = SPIKE_DMG if rng.randrange(0, SPIKE_DEN) == 0 else 0
                wrow.append(base + spike)
            run.append(wrow)
        runs.append(run)
    return runs

def apply_card(hp, dps):
    if hp <= HEAL_CUT:
        return min(START_HP, hp + HEAL_AMT), dps, "mend"
    return hp, dps + DPS_AMT, "dps"

def sim_arm(runs, arm, seed, h_crit, salt=0x42424242, trace_idx=None):
    rng = random.Random(seed ^ salt)
    clears = 0; mid_int = 0; earned = 0; spent = 0; unspent_dead = 0; total_delay = 0
    per_run_clear = []
    trace = []
    for ridx, run in enumerate(runs):
        hp, dps, xp = START_HP, START_DPS, 0
        banked = []
        alive = True
        want = (trace_idx is not None and ridx == trace_idx)
        for w, wrow in enumerate(run):
            for t, threat in enumerate(wrow):
                gidx = w * TICKS + t
                cleared = min(threat, dps)
                hp -= (threat - cleared)
                if hp <= 0:
                    alive = False
                    if want:
                        trace.append("  w%d.t%d threat=%d dps=%d hp=%d -> FALLEN (banked=%d)" % (w, t, threat, dps, hp, len(banked)))
                    break
                xp += cleared
                while xp >= XP_STEP:
                    xp -= XP_STEP; earned += 1; banked.append(gidx)
                    if arm == "pause_now":
                        mid_int += 1
                        hp, dps, kind = apply_card(hp, dps)
                        spent += 1; banked.pop()
                        if want:
                            trace.append(f"  w{w}.t{t} pause_now card={kind} hp={hp} dps={dps}")
                if banked:
                    open_now = (arm == "bank_manual" and hp <= h_crit) or (
                        arm == "random_open" and rng.randrange(0, NULL_DEN) < NULL_NUM
                    )
                    if open_now:
                        mid_int += 1; picked = []
                        while banked:
                            eg = banked.pop(0); total_delay += (gidx - eg)
                            hp, dps, kind = apply_card(hp, dps); spent += 1; picked.append(kind)
                        if want:
                            trace.append(f"  w{w}.t{t} {arm}_open cards={','.join(picked)} hp={hp} dps={dps}")
            if not alive:
                unspent_dead += len(banked)
                break
            end_idx = (w + 1) * TICKS - 1
            if banked:
                picked = []
                while banked:
                    eg = banked.pop(0); total_delay += (end_idx - eg)
                    hp, dps, kind = apply_card(hp, dps); spent += 1; picked.append(kind)
                if want:
                    trace.append(f"  w{w}.end supply cards={','.join(picked)} hp={hp} dps={dps}")
        if alive:
            clears += 1
            if want:
                trace.append("  result=CLEARED hp=%d dps=%d" % (hp, dps))
        per_run_clear.append(alive)
    m = len(runs)
    return {
        "clear": Fraction(clears, m),
        "mid_int": Fraction(mid_int, m),
        "delay": Fraction(total_delay, spent) if spent else Fraction(0),
        "earned": earned,
        "spent": spent,
        "unspent_dead": unspent_dead,
        "per_run_clear": per_run_clear,
        "trace": trace,
    }

def fs(x):
    return "%s (~%.4f)" % (x, float(x))

def gain_per_int(a, b):
    return (a["clear"] - b["clear"]) / a["mid_int"] if a["mid_int"] > 0 else Fraction(0)

def run_sim(out, o):
    runs = gen_runs(o["seed"], o["runs"])
    res = {}
    demo_idx = 0 if o["demo"] else None
    for arm in ("pause_now", "bank_only", "bank_manual", "random_open"):
        res[arm] = sim_arm(runs, arm, o["seed"], o["h_crit"], trace_idx=demo_idx)
    res["random_open_b"] = sim_arm(runs, "random_open", o["seed"], o["h_crit"], salt=0x13131313)

    L = ["w64-reward-timing-bank-vs-interrupt seed=%d runs=%d h_crit=%d null_q=%d/%d" % (
        o["seed"], o["runs"], o["h_crit"], NULL_NUM, NULL_DEN)]
    for arm in ("pause_now", "bank_only", "bank_manual", "random_open"):
        r = res[arm]
        L.append("%s clear=%s mid_int_per_run=%s delay_per_card=%s earned=%d spent=%d unspent_dead=%d" % (
            arm, fs(r["clear"]), fs(r["mid_int"]), fs(r["delay"]), r["earned"], r["spent"], r["unspent_dead"]))
        for vi, vil in enumerate(VILLAGES):
            vc = [r["per_run_clear"][i] for i in range(vi, o["runs"], 3)]
            L.append("%s village=%s runs=%d clear=%s" % (arm, vil, len(vc), fs(Fraction(sum(vc), len(vc)))))
    L.append("random_open_b clear=%s mid_int_per_run=%s" % (
        fs(res["random_open_b"]["clear"]), fs(res["random_open_b"]["mid_int"])))

    # Sanity checks (structural invariants)
    s1 = res["bank_only"]["mid_int"] == 0
    s2 = res["pause_now"]["delay"] == 0
    s3 = all(r["earned"] == r["spent"] + r["unspent_dead"] for r in res.values())
    L.append("S1 bank_only mid_int == 0 : %s" % ("HELD" if s1 else "FAILED"))
    L.append("S2 pause_now delay == 0 : %s" % ("HELD" if s2 else "FAILED"))
    L.append("S3 card conservation all arms : %s" % ("HELD" if s3 else "FAILED"))

    # Stress hypotheses (falsifiable)
    h1 = res["bank_manual"]["clear"] - res["bank_only"]["clear"]
    h2 = res["bank_manual"]["clear"] - res["random_open"]["clear"]
    h3 = gain_per_int(res["bank_manual"], res["bank_only"])
    n1 = res["random_open"]["clear"] - res["bank_only"]["clear"]
    n2 = res["random_open_b"]["clear"] - res["random_open"]["clear"]
    n3 = gain_per_int(res["random_open"], res["bank_only"])

    L.append("H1 bank_manual - bank_only clear >= %s : %s : %s" % (H1_BOUND, fs(h1), "HELD" if h1 >= H1_BOUND else "FAILED"))
    L.append("H2 bank_manual - random_open clear >= %s : %s : %s" % (H2_BOUND, fs(h2), "HELD" if h2 >= H2_BOUND else "FAILED"))
    L.append("H3 bank_manual gain_per_int >= %s : %s : %s" % (H3_BOUND, fs(h3), "HELD" if h3 >= H3_BOUND else "FAILED"))
    L.append("null(random_open) H1=%s H2=%s H3=%s" % (fs(n1), fs(n2), fs(n3)))
    L.append("primary_null=random_open baselines=pause_now,bank_only")

    verdict, reason = ("HOLD", "oracle_unmeasured") if o["oracle"] == "unmeasured" else ("HEALTHY", "measured")
    L.append("verdict=%s reason=%s on_unmeasured=HOLD" % (verdict, reason))

    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    if o["demo"]:
        D = ["demo run_index=0 seed=%d h_crit=%d" % (o["seed"], o["h_crit"])]
        for arm in ("pause_now", "bank_only", "bank_manual"):
            D.append("[%s]" % arm)
            D.extend(res[arm]["trace"])
        with open(os.path.join(out, "demo.out"), "w", encoding="ascii", newline="\n") as fh:
            fh.write("\n".join(D) + "\n")
    sys.stdout.write("%s %s\n" % (verdict, reason))
    return 0 if verdict == "HEALTHY" else 1

def main(argv):
    try:
        out, o = parse_args(argv)
        return run_sim(out, o)
    except Deny as d:
        sys.stderr.write("DENY %s%s\n" % (d.code, (": " + d.detail) if d.detail else ""))
        return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
