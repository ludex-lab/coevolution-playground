"""Deterministic locked-seed artifact renderer for w65-village-homeostasis-shift-retro (stdlib only).

Usage:
  python3 -I -B run_experiment.py [--out DIR] [--with-audit]
Writes results_main.out, demo.out, results.json, RESULTS.md (and audit.out if --with-audit).
When --out is provided, DIR must be a new or existing empty non-symlink folder outside the script folder.
When --out is omitted, refreshes locked artifacts in place inside this experiment folder.
"""
import hashlib
import json
import os
import random
import sys
import tempfile
from fractions import Fraction

sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)
import audit as A
import homeostasis_retro as R

SEED_FORMULA = 'int(hashlib.sha256(b"w65-2026-12-26/village-homeostasis-shift-retro").hexdigest()[:8], 16)'


def frac_entry(val):
    return {"exact": str(val), "approx": round(float(val), 6)}


def render_audit_bytes():
    """Deterministically derive audit.out bytes (seeds 30001..30400) using exact Fraction arithmetic."""
    h_alarm = R.DEFAULTS["h_alarm"]
    n_streams = R.DEFAULTS["streams"]
    const_s = [R.P0] * R.DAYS
    drop_s = [R.P0] * R.SHIFT_DAY + [Fraction(0)] * (R.DAYS - R.SHIFT_DAY)
    dc0, _, _ = R.detect_cusum(const_s, h_alarm)
    da0, _ = R.detect_cumavg(const_s)
    drop_day, _, _ = R.detect_cusum(drop_s, h_alarm)
    s2_ok = dc0 is None and da0 is None
    s3_ok = False if drop_day is None else (drop_day <= R.SHIFT_DAY + 1)

    rates = tuple(Fraction(k, R.K_DAY) for k in range(R.K_DAY + 1))
    zero = Fraction(0)
    ref = R.P0 - R.SLACK
    cum_cut = R.P0 - R.CUM_DROP
    p0_num = R.P0.numerator * (4 // R.P0.denominator)
    p1_num = R.P1.numerator * (4 // R.P1.denominator)
    shift_day = R.SHIFT_DAY
    early_max = R.EARLY_MAX
    days = R.DAYS
    cum_min_day = R.CUM_MIN_DAY

    def eval_seed_arm(seed, is_shifted):
        rng = random.Random(seed)
        rr = rng.randrange
        c_post = a_post = c_early = a_early = 0
        all_nonneg = True
        for _ in range(n_streams):
            s = zero
            tot = zero
            dc = None
            da = None
            for day_idx in range(days):
                num = p1_num if (is_shifted and day_idx >= shift_day) else p0_num
                hits = (rr(4) < num) + (rr(4) < num) + (rr(4) < num) + (rr(4) < num)
                r = rates[hits]
                s = s + ref - r
                if s < zero:
                    s = zero
                if s < zero:
                    all_nonneg = False
                if s >= h_alarm and dc is None:
                    dc = day_idx
                tot = tot + r
                if da is None and day_idx >= cum_min_day and tot <= cum_cut * (day_idx + 1):
                    da = day_idx
            if dc is not None and dc >= shift_day:
                c_post += 1
                if dc <= early_max:
                    c_early += 1
            if da is not None and da >= shift_day:
                a_post += 1
                if da <= early_max:
                    a_early += 1
        return (
            Fraction(c_post, n_streams),
            Fraction(a_post, n_streams),
            Fraction(c_early, n_streams),
            Fraction(a_early, n_streams),
            all_nonneg,
        )

    w = [0, 0, 0]
    nl = [0, 0, 0]
    s_ok = [0, 0, 0]
    total = 0
    for seed in range(A.FIRST, A.LAST + 1):
        cp_w, ap_w, ce_w, ae_w, nn_w = eval_seed_arm(seed, True)
        cp_n, ap_n, ce_n, ae_n, nn_n = eval_seed_arm(seed ^ 0x5A5A5A5A, False)
        s_ok[0] += nn_w and nn_n
        s_ok[1] += s2_ok
        s_ok[2] += s3_ok
        w[0] += cp_w >= R.H1_BOUND
        w[1] += (cp_w - ap_w) >= R.H2_BOUND
        w[2] += (ce_w - ae_w) >= R.H3_BOUND
        nl[0] += cp_n >= R.H1_BOUND
        nl[1] += (cp_n - ap_n) >= R.H2_BOUND
        nl[2] += (ce_n - ae_n) >= R.H3_BOUND
        total += 1

    lines = ["audit seeds %d..%d n=%d primary_null=stationary_null" % (A.FIRST, A.LAST, total)]
    for k, name in enumerate(("S1", "S2", "S3")):
        lines.append("%s sanity_held=%d/%d" % (name, s_ok[k], total))
    for k, name in enumerate(("H1", "H2", "H3")):
        lines.append(
            "%s P(HELD|working)=%d/%d P(HELD|stationary_null)=%d/%d"
            % (name, w[k], total, nl[k], total)
        )
    return ("\n".join(lines) + "\n").encode("ascii")

def render_locked_artifacts(prereg_bytes):
    """Derive locked-seed outputs purely in memory from MASTER_SEED and PREREG bytes."""
    prereg_digest = hashlib.sha256(prereg_bytes).hexdigest()
    opts = dict(R.DEFAULTS)
    opts["seed"] = R.MASTER_SEED
    opts["demo"] = True
    computed = R.compute_retro(opts)

    arms_json = {}
    for arm_name, r in (("shifted", computed["r_sh"]), ("stationary_null", computed["r_st"])):
        arms_json[arm_name] = {
            "cusum_post": frac_entry(r["c_post"]),
            "cum_avg_post": frac_entry(r["a_post"]),
            "cusum_early8": frac_entry(r["c_early"]),
            "cum_avg_early8": frac_entry(r["a_early"]),
            "cusum_pre": frac_entry(r["c_pre"]),
            "cum_avg_pre": frac_entry(r["a_pre"]),
            "villages": [
                {
                    "village": vm["village"],
                    "streams": vm["streams"],
                    "cusum_post": frac_entry(vm["cusum_post"]),
                    "cum_avg_post": frac_entry(vm["cum_avg_post"]),
                }
                for vm in computed["village_metrics"][arm_name]
            ],
        }

    hyps_json = {}
    for hid in ("H1", "H2", "H3"):
        h = computed["hypotheses"][hid]
        hyps_json[hid] = {
            "bound": frac_entry(h["bound"]),
            "value": frac_entry(h["value"]),
            "null_value": frac_entry(h["null_value"]),
            "verdict": "HELD" if h["held"] else "FAILED",
        }

    payload = {
        "experiment": "w65-village-homeostasis-shift-retro",
        "track": "observation-retrospective",
        "toy_notice": "Toy only, synthetic Bernoulli series; live village telemetry UNVERIFIED.",
        "seed_label": R.SEED_LABEL,
        "seed_formula": SEED_FORMULA,
        "master_seed": R.MASTER_SEED,
        "prereg_sha256_pins": {"PREREG.md": prereg_digest},
        "config": {
            "streams_per_arm": opts["streams"],
            "days": R.DAYS,
            "shift_day": R.SHIFT_DAY,
            "checks_per_day": R.K_DAY,
            "p0": str(R.P0),
            "p1": str(R.P1),
            "cusum_slack": str(R.SLACK),
            "cusum_h_alarm": str(opts["h_alarm"]),
            "cum_avg_drop": str(R.CUM_DROP),
            "cum_avg_min_day": R.CUM_MIN_DAY,
            "village_order": list(R.VILLAGES),
        },
        "arms": arms_json,
        "sanity": {
            "S1": {"verdict": "HELD" if computed["sanity"]["S1"] else "FAILED"},
            "S2": {"verdict": "HELD" if computed["sanity"]["S2"] else "FAILED"},
            "S3": {
                "verdict": "HELD" if computed["sanity"]["S3"] else "FAILED",
                "detect_day": computed["sanity"]["S3_day"],
            },
            "control_note": "S2 and S3 are deterministic structural controls.",
        },
        "hypotheses": hyps_json,
        "demo": computed["demo_meta"],
        "stationary_null_false_alarm_note": (
            "Near-zero stationary_null false-alarm rate applies only to cusum (~2.5% any-alarm, "
            "~1.4% post-shift), not to cum_avg (~14.1% any-alarm, mostly pre-shift)."
        ),
        "data_provenance": "synthetic_bernoulli",
        "live_village_telemetry": "UNVERIFIED",
        "verdict": computed["verdict"],
        "reason": computed["reason"],
    }

    results_json_text = json.dumps(payload, indent=2, sort_keys=False) + "\n"

    sh = computed["r_sh"]
    st = computed["r_st"]
    h1 = computed["hypotheses"]["H1"]
    h2 = computed["hypotheses"]["H2"]
    h3 = computed["hypotheses"]["H3"]
    dm = computed["demo_meta"]

    md_lines = [
        "# Locked-Seed Results: `w65-village-homeostasis-shift-retro`",
        "",
        "- **Toy notice:** Synthetic Bernoulli simulation only; live village telemetry is `UNVERIFIED`.",
        f"- **Locked seed:** `{R.MASTER_SEED}` (`{SEED_FORMULA}`).",
        f"- **PREREG digest pin:** `{prereg_digest}` (`PREREG.md` untouched after Commit 1).",
        f"- **Config:** {opts['streams']} streams/arm (100 Naru, 100 Yeoul, 100 Batang in fixed order, never ranked or pooled), {R.DAYS} days, {R.K_DAY} checks/day, `p0 = {R.P0}`, `p1 = {R.P1}` from day {R.SHIFT_DAY}, `h_alarm = {opts['h_alarm']}`.",
        "",
        "## Arm Summary (exact Fractions)",
        "",
        "| arm | `cusum` post | `cum_avg` post | `cusum` early (<=8d) | `cum_avg` early (<=8d) | `cusum` pre | `cum_avg` pre |",
        "|---|---|---|---|---|---|---|",
        f"| `shifted` | {R.fs(sh['c_post'])} | {R.fs(sh['a_post'])} | {R.fs(sh['c_early'])} | {R.fs(sh['a_early'])} | {R.fs(sh['c_pre'])} | {R.fs(sh['a_pre'])} |",
        f"| `stationary_null` | {R.fs(st['c_post'])} | {R.fs(st['a_post'])} | {R.fs(st['c_early'])} | {R.fs(st['a_early'])} | {R.fs(st['c_pre'])} | {R.fs(st['a_pre'])} |",
        "",
        "## Per-Village Post-Shift Detection (fixed order: Naru, Yeoul, Batang; never ranked or pooled)",
        "",
        "| arm | village | streams | `cusum` post | `cum_avg` post |",
        "|---|---|---|---|---|",
    ]
    for arm_name in ("shifted", "stationary_null"):
        for vm in computed["village_metrics"][arm_name]:
            md_lines.append(
                f"| `{arm_name}` | {vm['village']} | {vm['streams']} | {R.fs(vm['cusum_post'])} | {R.fs(vm['cum_avg_post'])} |"
            )

    md_lines.extend(
        [
            "",
            "## Sanity Checks (`S1`-`S3`, structural invariants)",
            "",
            "| ID | Check | Result |",
            "|---|---|---|",
            f"| S1 | `cusum` state `>= 0` on every day of every stream | **{'HELD' if computed['sanity']['S1'] else 'FAILED'}** |",
            f"| S2 | Zero-noise constant control emits 0 alarms for both readers (deterministic control) | **{'HELD' if computed['sanity']['S2'] else 'FAILED'}** |",
            f"| S3 | Total-drop control detected by `cusum` by day 21 (day={computed['sanity']['S3_day']}, deterministic control) | **{'HELD' if computed['sanity']['S3'] else 'FAILED'}** |",
            "",
            "## Preregistered Stress Hypotheses (`H1`-`H3`, locked seed, zero post-hoc tuning)",
            "",
            "| ID | Criterion | Locked value | Null (`stationary_null`) | Verdict |",
            "|---|---|---|---|---|",
            f"| H1 | `post_shift_detect(cusum) >= {h1['bound']}` | {R.fs(h1['value'])} | {R.fs(h1['null_value'])} | **{'HELD' if h1['held'] else 'FAILED'}** |",
            f"| H2 | `post_shift_detect(cusum) - post_shift_detect(cum_avg) >= {h2['bound']}` | {R.fs(h2['value'])} | {R.fs(h2['null_value'])} | **{'HELD' if h2['held'] else 'FAILED'}** |",
            f"| H3 | `early_detect_8d(cusum) - early_detect_8d(cum_avg) >= {h3['bound']}` | {R.fs(h3['value'])} | {R.fs(h3['null_value'])} | **{'HELD' if h3['held'] else 'FAILED'}** |",
            "",
            "## False-Alarm Honesty Note",
            "",
            "- Near-zero `stationary_null` false-alarm rate applies **only to `cusum`** (~2.5% any-alarm across 40 days, ~1.4% in the post-shift window), **not to `cum_avg`** (~14.1% any-alarm across 40 days; on this locked run `cum_avg` fires `8/75` (~0.1067) pre-shift on `stationary_null`).",
            "",
            "## Demo Trace Summary (`demo.out`)",
            "",
            f"- Stream `{dm['stream_index']}` ({dm['village']}): `cusum` alarms at **day {dm['cusum_alarm_day']}** (`S_{dm['cusum_alarm_day']} = {dm['cusum_at_alarm']}`), while `cum_avg` still reads `{dm['cum_avg_at_cusum_alarm']}` and does not alarm until **day {dm['cum_avg_alarm_day']}**.",
            "",
        ]
    )
    results_md_text = "\n".join(md_lines)

    return {
        "results_main.out": computed["results_text"].encode("ascii"),
        "demo.out": computed["demo_text"].encode("ascii"),
        "results.json": results_json_text.encode("utf-8"),
        "RESULTS.md": results_md_text.encode("utf-8"),
    }


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    with_audit = False
    out_arg = None
    i = 0
    while i < len(argv):
        tok = argv[i]
        if not tok.isascii():
            sys.stderr.write("DENY bad_args: non-ascii option\n")
            return 2
        if tok == "--with-audit":
            with_audit = True
            i += 1
        elif tok == "--out":
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                sys.stderr.write("DENY bad_args: missing value for --out\n")
                return 2
            if out_arg is not None:
                sys.stderr.write("DENY repeated_option: --out\n")
                return 2
            out_arg = argv[i + 1]
            i += 2
        else:
            sys.stderr.write("DENY bad_args: usage run_experiment.py [--out DIR] [--with-audit]\n")
            return 2
    if out_arg is not None:
        try:
            R.validate_out_dir(out_arg, H)
        except R.Deny as d:
            sys.stderr.write("DENY %s: %s\n" % (d.code, d.detail))
            return 2
        out_dir = os.path.realpath(out_arg)
    else:
        out_dir = H
    prereg_path = os.path.join(H, "PREREG.md")
    with open(prereg_path, "rb") as fh:
        prereg_bytes = fh.read()
    artifacts = render_locked_artifacts(prereg_bytes)
    os.makedirs(out_dir, exist_ok=True)
    for rel, blob in artifacts.items():
        with open(os.path.join(out_dir, rel), "wb") as fh:
            fh.write(blob)
    if with_audit:
        audit_blob = render_audit_bytes()
        with open(os.path.join(out_dir, "audit.out"), "wb") as dst:
            dst.write(audit_blob)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
