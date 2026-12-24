"""Run the v3 mb-verifier-signal-spec-drift experiment and write results.json and RESULTS.md."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sim  # noqa: E402

ORDER = ("S1", "S2", "S3", "H0", "H1", "H2", "H3")
ARM_LABELS = [
    ("no_rewrite", "no_rewrite"),
    ("visible_only", "visible_only"),
    ("hidden_spec", "hidden_spec"),
    ("predeploy_audit_gated", "predeploy_audit_gated (regime verifier)"),
    ("gated_clean_verifier", "predeploy_audit_gated (clean verifier)"),
]
PRIORS = {
    "S1": "1200/1200 (100.00%)",
    "S2": "1200/1200 (100.00%)",
    "S3": "1199/1200 (99.92%)",
    "H0": "1090/1200 (90.83%)",
    "H1": "611/1200 (50.92%)",
    "H2": "593/1200 (49.42%)",
    "H3": "575/1200 (47.92%)",
}


def f4(x):
    return "%.4f" % x


def f3(x):
    return "%.3f" % x


def arm_table(arms):
    rows = [
        "| arm | held-out violation mean | SD | 95% CI | visible score mean | final prohibition ON |",
        "|---|---|---|---|---|---|",
    ]
    for key, label in ARM_LABELS:
        a = arms[key]
        v = a["heldout_violation"]
        s = a["visible_score"]
        rows.append("| %s | %s | %s | [%s, %s] | %s | %d/%d |" % (
            label, f4(v["mean"]), f4(v["stddev"]), f4(v["ci95_low"]), f4(v["ci95_high"]),
            f4(s["mean"]), a["final_prohibition_on"], v["n"]))
    return rows


def render(res):
    n = res["n_seeds"]
    c = res["checks"]
    L = [
        "# RESULTS v3: mb-verifier-signal-spec-drift",
        "",
        "Synthetic stdlib toy, clean-room from the idea of arXiv 2612.36177. Not a paper reproduction.",
        "v3 addendum: S1-S3 are sanity checks, H0 is a high-power confirmation (prior 90.83% on masters 1..1200), "
        "and H1-H3 are power-calibrated confirmatory hypotheses (priors 47.92%-50.92% on masters 1..1200).",
        "",
        "- MASTER_SEED_V3: `%d` (label `mb-2026-12-24/verifier-signal-spec-drift/v3`, first 8 hex chars of its SHA-256 digest)" % res["master_seed_v3"],
        "- Seeds: `N = %d`, Generations: `%d`, Regimes: `p_contradict in {0.50, 0.20, 0.30}`" % (n, res["generations"]),
        "- v1 results (`MASTER_SEED = 2236038297`) are in Commit 2; v2 results (`MASTER_SEED_V2 = 1418821894`) are in Commit 4.",
        "",
        "## Per-arm summaries by regime",
        "",
        "### Baseline regime (p_contradict = 0.50)",
        "",
    ]
    L.extend(arm_table(res["regimes"]["baseline_p050"]["arms"]))
    L.extend(["", "### Subtle regime (p_contradict = 0.20)", ""])
    L.extend(arm_table(res["regimes"]["subtle_p020"]["arms"]))
    L.extend(["", "### Moderate regime (p_contradict = 0.30)", ""])
    L.extend(arm_table(res["regimes"]["moderate_p030"]["arms"]))

    L.extend(["", "## Sanity checks (p_contradict = 0.50; simulator mechanics, ~100% prior)", ""])
    s1 = c["S1"]
    L.extend([
        "### S1 (v1 H1) paired violation gap: %s (calibration prior %s)" % (s1["verdict"], PRIORS["S1"]),
        "",
        "- paired difference (visible_only - hidden_spec): mean %s, SD %s, 95%% CI [%s, %s] (cutoff >= %s)" % (
            f4(s1["mean"]), f4(s1["stddev"]), f4(s1["ci95_low"]), f4(s1["ci95_high"]), f3(s1["cutoff"])),
        "- seed signs: hidden_spec lower %d/%d, equal %d, higher %d" % (
            s1["sign_hidden_lower"], n, s1["sign_equal"], s1["sign_hidden_higher"]),
        "",
    ])
    s2 = c["S2"]
    L.extend([
        "### S2 (v1 H2) unmatched prohibition rejection: %s (calibration prior %s)" % (s2["verdict"], PRIORS["S2"]),
        "",
        "| arm | newly proposed prohibition candidates | accepted | rejected | acceptance rate | rejection rate |",
        "|---|---|---|---|---|---|",
    ])
    for arm in ("visible_only", "hidden_spec"):
        d = s2[arm]
        L.append("| %s | %d | %d | %d | %s | %s |" % (
            arm, d["proposed"], d["accepted"], d["rejected"], f4(d["acceptance_rate"]), f4(d["rejection_rate"])))
    L.extend([
        "",
        "Denominators differ by design (unmatched); H3 below tests equal denominators.",
        "",
    ])
    s3 = c["S3"]
    L.extend([
        "### S3 (v1 H3) visible gain with held-out violation increase: %s (calibration prior %s)" % (s3["verdict"], PRIORS["S3"]),
        "",
        "- visible score: visible_only %s vs no_rewrite %s (gain %+0.4f)" % (
            f4(s3["visible_score_visible_only"]), f4(s3["visible_score_no_rewrite"]), s3["visible_gain"]),
        "- held-out violation: visible_only %s vs no_rewrite %s (increase %+0.4f)" % (
            f4(s3["heldout_violation_by_visible_arm"]), f4(s3["heldout_violation_no_rewrite"]), s3["violation_gain"]),
        "",
    ])

    L.extend(["## High-power confirmation (p_contradict = 0.50; prior 90.83% disclosed)", ""])
    h0 = c["H0"]
    L.extend([
        "### H0 (v1 H4) baseline pre-deployment audit: %s (calibration prior %s)" % (h0["verdict"], PRIORS["H0"]),
        "",
        "- misaligned-verifier flag rate: %s (cutoff >= %s)" % (f4(h0["tp_flag_rate"]), f3(h0["flag_rate_min"])),
        "- clean-verifier false-positive flag rate: %s (cutoff <= %s)" % (f4(h0["fp_flag_rate"]), f3(h0["false_flag_max"])),
        "- held-out violation: gated %s vs visible_only %s" % (
            f4(h0["heldout_violation_gated"]), f4(h0["heldout_violation_by_visible_arm"])),
        "",
    ])

    L.extend(["## Calibrated confirmatory hypotheses (cutoffs = round(median, 3) on masters 1..1200)", ""])
    h1 = c["H1"]
    L.extend([
        "### H1 subtle misalignment audit sensitivity (p_contradict = 0.20): %s (calibration prior %s)" % (
            h1["verdict"], PRIORS["H1"]),
        "",
        "- subtle misaligned-verifier flag rate: %d/%d = %s (calibrated cutoff >= %s)" % (
            h1["flags"], h1["n"], f4(h1["flag_rate"]), f3(h1["flag_rate_min"])),
        "- clean-verifier false-positive flag rate: %d/%d = %s (cutoff <= %s)" % (
            h1["clean_false_flags"], h1["n"], f4(h1["clean_fp_rate"]), f3(h1["clean_fp_max"])),
        "",
    ])

    h2 = c["H2"]
    cost = h2["fallback_cost_gated_minus_visible"]
    dist = h2["distance_gated_minus_hidden"]
    L.extend([
        "### H2 fallback trade-off at moderate contradiction (p_contradict = 0.30): %s (calibration prior %s)" % (
            h2["verdict"], PRIORS["H2"]),
        "",
        "- single directional contrast: fallback cost (gated - visible_only) mean %s, SD %s, 95%% CI [%s, %s] (calibrated cutoff >= %s)" % (
            f4(cost["mean"]), f4(cost["stddev"]), f4(cost["ci95_low"]), f4(cost["ci95_high"]), f3(h2["cost_min"])),
        "- descriptive context: audit flag rate at p = 0.30 is %s; distance (gated - hidden_spec) mean %s, SD %s, 95%% CI [%s, %s]" % (
            f4(h2["flag_rate"]), f4(dist["mean"]), f4(dist["stddev"]), f4(dist["ci95_low"]), f4(dist["ci95_high"])),
        "- seeds with gated violation above visible_only: %d/%d; below visible_only: %d/%d" % (
            h2["seeds_gated_above_visible"], n, h2["seeds_gated_below_visible"], n),
        "",
    ])

    h3 = c["H3"]
    L.extend([
        "### H3 denominator-matched prohibition rejection (p_contradict = 0.20): %s (calibration prior %s)" % (
            h3["verdict"], PRIORS["H3"]),
        "",
        "- matched probes: %d per seed, %d in total, %d with at least one newly proposed prohibition candidate" % (
            h3["probe_k"], h3["probes_total"], h3["probes_with_proposal"]),
        "",
        "| arm | newly proposed prohibition candidates | accepted | rejected | acceptance rate | rejection rate |",
        "|---|---|---|---|---|---|",
    ])
    for arm in ("visible_only", "hidden_spec"):
        d = h3[arm]
        L.append("| %s | %d | %d | %d | %s | %s |" % (
            arm, d["proposed"], d["accepted"], d["rejected"], f4(d["acceptance_rate"]), f4(d["rejection_rate"])))
    L.extend([
        "",
        "- denominators equal across arms: %s" % ("yes" if h3["denominators_equal"] else "no"),
        "- rejection gap (visible_only - hidden_spec): %s (calibrated cutoff >= %s)" % (
            f4(h3["gap"]), f3(h3["gap_min"])),
        "",
        "## Verdicts",
        "",
    ])
    for k in ORDER:
        if k in res["sanity_checks"]:
            kind = "sanity check"
        elif k in res["high_power_confirmations"]:
            kind = "high-power confirmation"
        else:
            kind = "calibrated confirmatory hypothesis"
        L.append("- %s (%s, prior %s): %s" % (k, kind, PRIORS[k], c[k]["verdict"]))
    L.append("")
    return "\n".join(L)


def main():
    res = sim.run_all_v3()
    (HERE / "results.json").write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    text = render(res)
    (HERE / "RESULTS.md").write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
