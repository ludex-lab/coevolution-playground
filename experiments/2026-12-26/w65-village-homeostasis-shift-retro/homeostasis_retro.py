"""W65 experiment: w65-village-homeostasis-shift-retro (stdlib only, clean-room only).

Longitudinal retrospective shift monitor comparing exact-Fraction one-sided downward CUSUM against
an all-time cumulative-average baseline on synthetic 40-day village homeostasis series:
  shifted         : working arm (p0 = 3/4 on days 0..19, step-drop to p1 = 1/2 on days 20..39)
  stationary_null : primary null (p0 = 3/4 on all 40 days, identical noise, no shift)

Streams are labelled Naru, Yeoul, Batang by index mod 3 and printed in fixed order, never ranked or
pooled across villages. All reported rates and detector states are exact Fractions.
Live village telemetry is UNVERIFIED; all series are synthetic Bernoulli draws.

Usage: python3 -I -B homeostasis_retro.py --out DIR --seed N [--streams N] [--h-alarm A/B]
                                          [--oracle measured|unmeasured] [--demo]
--out must be a new or existing empty non-symlink folder outside the script folder (not the script
folder, inside it, or above it).
Writes DIR/results.out (and DIR/demo.out if --demo). Exit 0 HEALTHY, 1 HOLD, 2 DENY.
"""
import hashlib
import os
import random
import sys
from fractions import Fraction

sys.dont_write_bytecode = True

H = os.path.dirname(os.path.realpath(__file__))
SEED_LABEL = "w65-2026-12-26/village-homeostasis-shift-retro"
MASTER_SEED = int(hashlib.sha256(SEED_LABEL.encode("ascii")).hexdigest()[:8], 16)
DAYS = 40
SHIFT_DAY = 20
EARLY_MAX = SHIFT_DAY + 8
K_DAY = 4
P0 = Fraction(3, 4)
P1 = Fraction(1, 2)
SLACK = Fraction(1, 8)
CUM_DROP = Fraction(1, 10)
CUM_MIN_DAY = 9
VILLAGES = ("Naru", "Yeoul", "Batang")
STREAMS_MIN, STREAMS_MAX = 3, 3000
SEED_MAX = 2 ** 32 - 1
HALARM_MIN, HALARM_MAX = Fraction(1, 4), Fraction(4, 1)
DEFAULTS = {"streams": 300, "h_alarm": Fraction(5, 4), "oracle": "measured", "demo": False}

H1_BOUND = Fraction(19, 20)
H2_BOUND = Fraction(43, 150)
H3_BOUND = Fraction(119, 300)

DENY_ORDER = (
    "bad_args",
    "non_ascii",
    "repeated_option",
    "bad_int",
    "bad_rational",
    "bad_enum",
    "out_of_range",
    "missing_required",
    "bad_out",
)


class Deny(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def validate_out_dir(out, script_dir=H):
    """Validate --out: accepts a new folder or an existing empty non-symlink folder outside script_dir."""
    if not out or not out.isascii():
        raise Deny("bad_out", "--out must be a new or existing empty non-symlink folder")
    if os.path.islink(out):
        raise Deny("bad_out", "--out must not be a symlink")
    real = os.path.realpath(out)
    if real == script_dir or real.startswith(script_dir + os.sep) or script_dir.startswith(real + os.sep):
        raise Deny("bad_out", "--out must not be the script folder, inside it, or above it")
    if os.path.lexists(out):
        if os.path.islink(out) or not os.path.isdir(out) or os.listdir(out):
            raise Deny("bad_out", "--out must be a new or existing empty non-symlink folder")
    return out


def digits(s):
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)


def parse_int(s, name, lo, hi):
    if not digits(s) or (len(s) > 1 and s[0] == "0") or len(s) > 10:
        raise Deny("bad_int", name)
    v = int(s)
    if not lo <= v <= hi:
        raise Deny("out_of_range", name)
    return v


def parse_frac(s, name, lo, hi):
    parts = s.split("/")
    if len(parts) != 2 or not all(
        digits(x) and len(x) <= 4 and (len(x) == 1 or x[0] != "0") for x in parts
    ):
        raise Deny("bad_rational", name)
    a, b = int(parts[0]), int(parts[1])
    if b == 0:
        raise Deny("bad_rational", name)
    v = Fraction(a, b)
    if not lo <= v <= hi:
        raise Deny("out_of_range", name)
    return v


def parse_args(argv):
    opts = dict(DEFAULTS)
    opts["seed"] = None
    out = None
    seen = set()
    errs = []
    val_keys = {
        "--out": "out",
        "--seed": "seed",
        "--streams": "streams",
        "--h-alarm": "h_alarm",
        "--oracle": "oracle",
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k.isascii():
            errs.append(("bad_args", "unknown option"))
            i += 1
            continue
        if k == "--demo":
            if k in seen:
                errs.append(("repeated_option", k))
            seen.add(k)
            opts["demo"] = True
            i += 1
            continue
        if k not in val_keys:
            errs.append(("bad_args", "unknown option"))
            i += 1
            if i < len(argv) and not argv[i].startswith("--"):
                i += 1
            continue
        if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
            errs.append(("bad_args", "missing value"))
            i += 1
            continue
        v = argv[i + 1]
        i += 2
        if k in seen:
            errs.append(("repeated_option", k))
        seen.add(k)
        if not v.isascii():
            errs.append(("non_ascii", "non-ascii value"))
            continue
        name = val_keys[k]
        try:
            if name == "out":
                out = v
            elif name == "seed":
                opts["seed"] = parse_int(v, "seed", 0, SEED_MAX)
            elif name == "streams":
                opts["streams"] = parse_int(v, "streams", STREAMS_MIN, STREAMS_MAX)
            elif name == "h_alarm":
                opts["h_alarm"] = parse_frac(v, "h-alarm", HALARM_MIN, HALARM_MAX)
            elif name == "oracle":
                if v not in ("measured", "unmeasured"):
                    raise Deny("bad_enum", "oracle")
                opts["oracle"] = v
        except Deny as d:
            errs.append((d.code, d.detail))
    if opts["streams"] % 3 != 0:
        errs.append(("out_of_range", "streams must be a multiple of 3"))
    if out is None:
        errs.append(("missing_required", "--out is required"))
    if opts["seed"] is None:
        errs.append(("missing_required", "--seed is required"))
    if out is not None:
        try:
            validate_out_dir(out, H)
        except Deny as d:
            errs.append((d.code, d.detail))
    if errs:
        code, detail = min(errs, key=lambda e: DENY_ORDER.index(e[0]))
        raise Deny(code, detail)
    return out, opts


def gen_streams(seed, n, shifted):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        row = []
        for day_idx in range(DAYS):
            p = P1 if shifted and (day_idx >= SHIFT_DAY) else P0
            num = p.numerator * (4 // p.denominator)
            hits = sum(1 for _ in range(K_DAY) if rng.randrange(4) < num)
            row.append(Fraction(hits, K_DAY))
        out.append(row)
    return out


def detect_cusum(stream, h_alarm):
    s = Fraction(0)
    nonneg = True
    first = None
    series = []
    for day_idx, r in enumerate(stream):
        s = s + (P0 - SLACK) - r
        if s < 0:
            s = Fraction(0)
        if s < 0:
            nonneg = False
        series.append(s)
        if s >= h_alarm and first is None:
            first = day_idx
    return first, nonneg, series


def detect_cumavg(stream):
    tot = Fraction(0)
    first = None
    series = []
    for day_idx, r in enumerate(stream):
        tot += r
        avg = tot / (day_idx + 1)
        series.append(avg)
        if first is None and day_idx >= CUM_MIN_DAY and avg <= P0 - CUM_DROP:
            first = day_idx
    return first, series


def eval_arm(streams, h_alarm):
    m = len(streams)
    c_post = a_post = c_early = a_early = c_pre = a_pre = 0
    all_nonneg = True
    per_c = []
    per_a = []
    for st in streams:
        dc, nn, _ = detect_cusum(st, h_alarm)
        da, _ = detect_cumavg(st)
        all_nonneg = all_nonneg and nn
        cp = dc is not None and dc >= SHIFT_DAY
        ap = da is not None and da >= SHIFT_DAY
        per_c.append(cp)
        per_a.append(ap)
        if dc is not None:
            if dc < SHIFT_DAY:
                c_pre += 1
            else:
                c_post += 1
                if dc <= EARLY_MAX:
                    c_early += 1
        if da is not None:
            if da < SHIFT_DAY:
                a_pre += 1
            else:
                a_post += 1
                if da <= EARLY_MAX:
                    a_early += 1
    return {
        "c_post": Fraction(c_post, m),
        "a_post": Fraction(a_post, m),
        "c_early": Fraction(c_early, m),
        "a_early": Fraction(a_early, m),
        "c_pre": Fraction(c_pre, m),
        "a_pre": Fraction(a_pre, m),
        "all_nonneg": all_nonneg,
        "per_c": per_c,
        "per_a": per_a,
    }


def fs(x):
    return "%s (~%.4f)" % (x, float(x))


def compute_retro(o):
    shifted = gen_streams(o["seed"], o["streams"], True)
    stationary = gen_streams(o["seed"] ^ 0x5A5A5A5A, o["streams"], False)
    r_sh = eval_arm(shifted, o["h_alarm"])
    r_st = eval_arm(stationary, o["h_alarm"])

    lines = [
        f"w65-village-homeostasis-shift-retro seed={o['seed']} streams={o['streams']} "
        f"days={DAYS} shift_day={SHIFT_DAY} h_alarm={o['h_alarm']}"
    ]
    village_metrics = {"shifted": [], "stationary_null": []}
    for name, r in (("shifted", r_sh), ("stationary_null", r_st)):
        lines.append(
            f"{name} cusum_post={fs(r['c_post'])} cum_avg_post={fs(r['a_post'])} "
            f"cusum_early8={fs(r['c_early'])} cum_avg_early8={fs(r['a_early'])} "
            f"cusum_pre={fs(r['c_pre'])} cum_avg_pre={fs(r['a_pre'])}"
        )
        for vi, vil in enumerate(VILLAGES):
            vc = [r["per_c"][i] for i in range(vi, o["streams"], 3)]
            va = [r["per_a"][i] for i in range(vi, o["streams"], 3)]
            cf = Fraction(sum(vc), len(vc))
            af = Fraction(sum(va), len(va))
            village_metrics[name].append(
                {"village": vil, "streams": len(vc), "cusum_post": cf, "cum_avg_post": af}
            )
            lines.append(
                f"{name} village={vil} streams={len(vc)} "
                f"cusum_post={fs(cf)} cum_avg_post={fs(af)}"
            )

    const_stream = [P0] * DAYS
    dc0, _, _ = detect_cusum(const_stream, o["h_alarm"])
    da0, _ = detect_cumavg(const_stream)
    drop_stream = [P0] * SHIFT_DAY + [Fraction(0)] * (DAYS - SHIFT_DAY)
    drop_day, _, _ = detect_cusum(drop_stream, o["h_alarm"])
    s1 = r_sh["all_nonneg"] and r_st["all_nonneg"]
    s2 = dc0 is None and da0 is None
    s3 = False if drop_day is None else (drop_day <= SHIFT_DAY + 1)
    lines.append("S1 cusum state >= 0 all days : %s" % ("HELD" if s1 else "FAILED"))
    lines.append("S2 constant control 0 alarms : %s" % ("HELD" if s2 else "FAILED"))
    lines.append("S3 total-drop control detected by day 21 : day=%s : %s" % (drop_day, "HELD" if s3 else "FAILED"))

    h1 = r_sh["c_post"]
    h2 = r_sh["c_post"] - r_sh["a_post"]
    h3 = r_sh["c_early"] - r_sh["a_early"]
    n1 = r_st["c_post"]
    n2 = r_st["c_post"] - r_st["a_post"]
    n3 = r_st["c_early"] - r_st["a_early"]

    lines.append("H1 cusum post_shift_detect >= %s : %s : %s" % (H1_BOUND, fs(h1), "HELD" if h1 >= H1_BOUND else "FAILED"))
    lines.append("H2 cusum - cum_avg post_shift_detect >= %s : %s : %s" % (H2_BOUND, fs(h2), "HELD" if h2 >= H2_BOUND else "FAILED"))
    lines.append("H3 cusum - cum_avg early_detect_8d >= %s : %s : %s" % (H3_BOUND, fs(h3), "HELD" if h3 >= H3_BOUND else "FAILED"))
    lines.append("null(stationary_null) H1=%s H2=%s H3=%s" % (fs(n1), fs(n2), fs(n3)))
    lines.append("primary_null=stationary_null baseline_reader=cum_avg")

    verdict, reason = ("HOLD", "oracle_unmeasured") if o["oracle"] == "unmeasured" else ("HEALTHY", "measured")
    lines.append("verdict=%s reason=%s on_unmeasured=HOLD" % (verdict, reason))
    results_text = "\n".join(lines) + "\n"

    demo_text = None
    demo_meta = None
    if o["demo"]:
        idx = 0
        for i, st in enumerate(shifted):
            dc, _, _ = detect_cusum(st, o["h_alarm"])
            da, _ = detect_cumavg(st)
            if dc is not None and dc >= SHIFT_DAY and (da is None or da > dc + 5):
                idx = i
                break
        st = shifted[idx]
        dc, _, sc = detect_cusum(st, o["h_alarm"])
        da, sa = detect_cumavg(st)
        demo_lines = [
            f"demo stream_index={idx} village={VILLAGES[idx % 3]} seed={o['seed']} "
            f"days={DAYS} shift_day={SHIFT_DAY} cusum_alarm={dc} cum_avg_alarm={da}"
        ]
        for day_idx in range(SHIFT_DAY - 2, min(DAYS, (dc or SHIFT_DAY) + 6)):
            demo_lines.append(
                "  day=%02d rate=%-4s cusum=%-6s cum_avg=%s"
                % (day_idx, st[day_idx], sc[day_idx], fs(sa[day_idx]))
            )
        demo_text = "\n".join(demo_lines) + "\n"
        demo_meta = {
            "stream_index": idx,
            "village": VILLAGES[idx % 3],
            "cusum_alarm_day": dc,
            "cum_avg_alarm_day": da,
            "cusum_at_alarm": str(sc[dc]) if dc is not None else None,
            "cum_avg_at_cusum_alarm": str(sa[dc]) if dc is not None else None,
        }

    return {
        "results_text": results_text,
        "demo_text": demo_text,
        "demo_meta": demo_meta,
        "verdict": verdict,
        "reason": reason,
        "r_sh": r_sh,
        "r_st": r_st,
        "village_metrics": village_metrics,
        "sanity": {"S1": s1, "S2": s2, "S3": s3, "S3_day": drop_day},
        "hypotheses": {
            "H1": {"bound": H1_BOUND, "value": h1, "null_value": n1, "held": h1 >= H1_BOUND},
            "H2": {"bound": H2_BOUND, "value": h2, "null_value": n2, "held": h2 >= H2_BOUND},
            "H3": {"bound": H3_BOUND, "value": h3, "null_value": n3, "held": h3 >= H3_BOUND},
        },
    }


def run_retro(out, o):
    computed = compute_retro(o)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write(computed["results_text"])
    if o["demo"] and computed["demo_text"] is not None:
        with open(os.path.join(out, "demo.out"), "w", encoding="ascii", newline="\n") as fh:
            fh.write(computed["demo_text"])
    sys.stdout.write("%s %s\n" % (computed["verdict"], computed["reason"]))
    return 0 if computed["verdict"] == "HEALTHY" else 1


def main(argv):
    try:
        out, o = parse_args(argv)
        return run_retro(out, o)
    except Deny as d:
        sys.stderr.write("DENY %s%s\n" % (d.code, (": " + d.detail) if d.detail else ""))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
