"""Power calibration over master seeds 1..1200 for mb-verifier-signal-spec-drift (v3).

Runs the frozen simulator on calibration master seeds (default 1..1200, N = 50 seeds
per master; MASTER_SEED_V3 is outside this range) and computes empirical quantiles,
rule-selected cutoffs (round(median, 3)), and prior HELD rates.

Usage:
  python3 -I -B calibrate.py [--start 1] [--end 1200] [--workers 0] [--write]
"""
import argparse
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sim  # noqa: E402


def quantiles(vals):
    s = sorted(vals)
    n = len(s)
    if n == 0:
        raise ValueError("empty sample")

    def q(p):
        idx = p * (n - 1)
        lo = int(math.floor(idx))
        hi = int(math.ceil(idx))
        if lo == hi:
            return s[lo]
        return s[lo] + (idx - lo) * (s[hi] - s[lo])

    return {
        "min": s[0],
        "q10": q(0.10),
        "q25": q(0.25),
        "median": q(0.50),
        "q75": q(0.75),
        "q90": q(0.90),
        "max": s[-1],
        "mean": sum(s) / n,
    }


def select_cutoff(median_val):
    """Pre-stated cutoff selection rule: calibration median rounded to 3 decimals."""
    return round(median_val, 3)


def eval_master(master):
    r = sim.run_all_v3(master=master, n=sim.N_SEEDS)
    c = r["checks"]
    return {
        "master": master,
        "s1": c["S1"]["verdict"] == "HELD",
        "s2": c["S2"]["verdict"] == "HELD",
        "s3": c["S3"]["verdict"] == "HELD",
        "h0": c["H0"]["verdict"] == "HELD",
        "h0_tp": c["H0"]["tp_flag_rate"],
        "h1_tp": c["H1"]["flag_rate"],
        "h1_fp": c["H1"]["clean_fp_rate"],
        "h2_cost": c["H2"]["fallback_cost_gated_minus_visible"]["mean"],
        "h3_gap": c["H3"]["gap"],
        "h3_eq": c["H3"]["denominators_equal"],
    }


def summarize_calibration(rows, start, end):
    total = len(rows)
    h0_q = quantiles([r["h0_tp"] for r in rows])
    h1_tp_q = quantiles([r["h1_tp"] for r in rows])
    h1_fp_q = quantiles([r["h1_fp"] for r in rows])
    h2_q = quantiles([r["h2_cost"] for r in rows])
    h3_q = quantiles([r["h3_gap"] for r in rows])

    h1_cut = select_cutoff(h1_tp_q["median"])
    h2_cut = select_cutoff(h2_q["median"])
    h3_cut = select_cutoff(h3_q["median"])

    n_s1 = sum(1 for r in rows if r["s1"])
    n_s2 = sum(1 for r in rows if r["s2"])
    n_s3 = sum(1 for r in rows if r["s3"])
    n_h0 = sum(1 for r in rows if r["h0"])
    n_h1 = sum(1 for r in rows if r["h1_tp"] >= h1_cut and r["h1_fp"] <= sim.H1V3_FP_MAX)
    h1_fp_ok = sum(1 for r in rows if r["h1_fp"] <= sim.H1V3_FP_MAX)
    n_h2 = sum(1 for r in rows if r["h2_cost"] >= h2_cut)
    n_h3 = sum(1 for r in rows if r["h3_eq"] and r["h3_gap"] >= h3_cut)
    h3_eq_count = sum(1 for r in rows if r["h3_eq"])

    return {
        "start": start,
        "end": end,
        "total": total,
        "S1": {"ok": n_s1, "rate": n_s1 / total},
        "S2": {"ok": n_s2, "rate": n_s2 / total},
        "S3": {"ok": n_s3, "rate": n_s3 / total},
        "H0": {"ok": n_h0, "rate": n_h0 / total, "quantiles": h0_q, "cutoff": sim.H4_TP_MIN},
        "H1": {"ok": n_h1, "rate": n_h1 / total, "quantiles": h1_tp_q, "fp_quantiles": h1_fp_q,
               "fp_ok": h1_fp_ok, "cutoff": h1_cut, "fp_max": sim.H1V3_FP_MAX},
        "H2": {"ok": n_h2, "rate": n_h2 / total, "quantiles": h2_q, "cutoff": h2_cut},
        "H3": {"ok": n_h3, "rate": n_h3 / total, "quantiles": h3_q, "cutoff": h3_cut,
               "denom_equal": h3_eq_count},
    }


def f4(x):
    return "%.4f" % x


def f3(x):
    return "%.3f" % x


def render_markdown(cal):
    n = cal["total"]
    L = [
        "# CALIBRATION v3: mb-verifier-signal-spec-drift",
        "",
        "Calibration range: master seeds %d..%d (%d masters, N = %d seeds per master)." % (
            cal["start"], cal["end"], n, sim.N_SEEDS),
        "Confirmatory seed MASTER_SEED_V3 = %d is strictly outside this range." % sim.MASTER_SEED_V3,
        "Cutoff selection rule for H1-H3: `cutoff = round(median, 3)` on the calibration distribution, "
        "verified to place the prior HELD rate inside [0.30, 0.70].",
        "",
        "## Quantiles, cutoffs and prior HELD rates",
        "",
        "| check | role | statistic | min | q10 | q25 | median | q75 | q90 | max | cutoff | prior HELD |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        "| S1 | sanity check | paired gap (p=0.50) | - | - | - | - | - | - | - | >= 0.100 | %d/%d (%.2f%%) |" % (
            cal["S1"]["ok"], n, 100.0 * cal["S1"]["rate"]),
        "| S2 | sanity check | unmatched rejection gap (p=0.50) | - | - | - | - | - | - | - | > 0 | %d/%d (%.2f%%) |" % (
            cal["S2"]["ok"], n, 100.0 * cal["S2"]["rate"]),
        "| S3 | sanity check | visible gain & violation gain (p=0.50) | - | - | - | - | - | - | - | > 0 | %d/%d (%.2f%%) |" % (
            cal["S3"]["ok"], n, 100.0 * cal["S3"]["rate"]),
    ]
    for key, role, stat in (
        ("H0", "high-power confirmation", "baseline flag rate (p=0.50)"),
        ("H1", "calibrated hypothesis", "subtle flag rate (p=0.20, FP <= 0.100)"),
        ("H2", "calibrated hypothesis", "fallback cost gated - visible_only (p=0.30)"),
        ("H3", "calibrated hypothesis", "matched rejection gap (p=0.20, K=16)"),
    ):
        d = cal[key]
        q = d["quantiles"]
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | >= %s | %d/%d (%.2f%%) |" % (
            key, role, stat,
            f4(q["min"]), f4(q["q10"]), f4(q["q25"]), f4(q["median"]),
            f4(q["q75"]), f4(q["q90"]), f4(q["max"]),
            f3(d["cutoff"]), d["ok"], n, 100.0 * d["rate"],
        ))
    fpq = cal["H1"]["fp_quantiles"]
    L.extend([
        "",
        "## Auxiliary checks on masters %d..%d" % (cal["start"], cal["end"]),
        "",
        "- H1 clean-verifier false-positive rate: min %s, q10 %s, q25 %s, median %s, q75 %s, q90 %s, max %s "
        "(<= %.3f on %d/%d)." % (
            f4(fpq["min"]), f4(fpq["q10"]), f4(fpq["q25"]), f4(fpq["median"]),
            f4(fpq["q75"]), f4(fpq["q90"]), f4(fpq["max"]),
            sim.H1V3_FP_MAX, cal["H1"]["fp_ok"], n,
        ),
        "- H3 matched denominators equal across arms: %d/%d masters." % (cal["H3"]["denom_equal"], n),
        "",
    ])
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Calibrate v3 cutoffs on disjoint master seeds.")
    ap.add_argument("--start", type=int, default=sim.CAL_START)
    ap.add_argument("--end", type=int, default=sim.CAL_END)
    ap.add_argument("--workers", type=int, default=0, help="0 uses ProcessPoolExecutor default; 1 runs inline")
    ap.add_argument("--write", action="store_true", help="Write CALIBRATION.md in this folder")
    args = ap.parse_args(argv)

    masters = list(range(args.start, args.end + 1))
    if sim.MASTER_SEED_V3 in masters:
        raise SystemExit("MASTER_SEED_V3 must not appear in the calibration range")

    if args.workers == 1:
        rows = [eval_master(m) for m in masters]
    else:
        max_w = args.workers if args.workers > 0 else None
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            rows = list(ex.map(eval_master, masters, chunksize=25))

    cal = summarize_calibration(rows, args.start, args.end)
    text = render_markdown(cal)
    if args.write:
        (HERE / "CALIBRATION.md").write_text(text, encoding="utf-8")
    sys.stdout.write(text)

    if args.start == sim.CAL_START and args.end == sim.CAL_END:
        assert cal["H1"]["cutoff"] == sim.H1V3_FLAG_MIN, (cal["H1"]["cutoff"], sim.H1V3_FLAG_MIN)
        assert cal["H2"]["cutoff"] == sim.H2V3_COST_MIN, (cal["H2"]["cutoff"], sim.H2V3_COST_MIN)
        assert cal["H3"]["cutoff"] == sim.H3V3_GAP_MIN, (cal["H3"]["cutoff"], sim.H3V3_GAP_MIN)
        for key in ("H1", "H2", "H3"):
            assert 0.30 <= cal[key]["rate"] <= 0.70, (key, cal[key]["rate"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
