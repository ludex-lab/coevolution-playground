#!/usr/bin/env python3
"""Deterministic demo; its output is committed as transcript.md."""
import os
import sys
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reliability_floor as gate  # noqa: E402
import sim  # noqa: E402

out = ["# w51 demo transcript", "", "Clean-room toy. Formulas are ours; no paper number is reproduced.", ""]
out.append("## Worked model rows (item_fixed, exact Fractions, 6 dp, unit: rate)")
out.append("")
rows = [("pi=0.74 Se=0.95 Sp=0.30 K=3", F("0.74"), F("0.95"), F("0.30"), 3, F(0)),
        ("pi=0.74 Se=0.95 Sp=0.30 K=1", F("0.74"), F("0.95"), F("0.30"), 1, F(0)),
        ("pi=0.60 Se=0.95 Sp=0.80 K=3", F("0.60"), F("0.95"), F("0.80"), 3, F(0)),
        ("pi=0.60 Se=0.95 Sp=0.80 K=3 sticky rho=0.8", F("0.60"), F("0.95"), F("0.80"), 3, F("0.8")),
        ("inverted pi=0.60 Se=0.30 Sp=0.40 K=1", F("0.60"), F("0.30"), F("0.40"), 1, F(0))]
for name, pi, se, sp, K, rho in rows:
    q1, q0 = sim.gate_rates(se, sp, K, rho)
    r = sim.reported(pi, q1, q0)
    out.append("- %s: q1=%s q0=%s J=%s r=%s slip=%s rg=%s" % (name, gate.fmt(q1), gate.fmt(q0), gate.fmt(q1 - q0),
               gate.fmt(r), gate.fmt_s(r - pi), gate.fmt(sim.rogan_gladen(r, q1, q0))))
q1, q0 = sim.gate_rates(F("0.95"), F("0.8"), 3, F("0.8"))
r = sim.reported(F("0.6"), q1, q0)
b1, b0 = sim.iid_baseline(F("0.95"), F("0.8"), 3)
out.append("- sticky truth, iid baseline extrapolated from K=1: rg=%s vs pi=0.600000 (error %s); calibrated at K: %s"
           % (gate.fmt(sim.rogan_gladen(r, b1, b0)), gate.fmt_s(sim.rogan_gladen(r, b1, b0) - F("0.6")),
              gate.fmt(sim.rogan_gladen(r, q1, q0))))
fall = ", ".join(gate.fmt(a - b) for a, b in (sim.gate_rates(F("0.95"), F("0.3"), k) for k in (1, 2, 3)))
rise = ", ".join(gate.fmt(a - b) for a, b in (sim.gate_rates(F("0.3"), F("1"), k) for k in (1, 2, 3)))
out.append("- sign(J_K) = sign(Se + Sp - 1): falling Se=0.95 Sp=0.3 K=1..3: %s; rising Se=0.3 Sp=1.0 K=1..3: %s" % (fall, rise))
out.append("")
out.append("## Gate on fixtures")
for name in ("healthy_k1", "inflated_k3", "deflated_strict", "below_floor_k3", "inverted_k3", "j_zero",
             "k_mismatch_low", "unattested", "stratified_far", "clipped_rg", "slip_exact_tol"):
    code, text, err = gate.main(["x", os.path.join(HERE, "fixtures", name, "case.json")])
    out.append("")
    out.append("### %s (exit %d)" % (name, code))
    out.append("")
    out.append("~~~")
    out.extend(line for line in text.splitlines() if not line.startswith(("case ", "calibration ", "thresholds ")))
    out.append("~~~")
code, text, err = gate.main(["x", os.path.join(HERE, "fixtures", "deny", "deep_list", "case.json")])
out.append("")
out.append("### deny/deep_list (exit %d)" % code)
out.append("")
out.append("~~~")
out.append(err.rstrip("\n"))
out.append("~~~")
out.append("")
out.append("The tool cannot detect calibration shift: it trusts the attestation that gold pairs are a random or")
out.append("class-stratified sample of the same gated items. Without that attestation the best verdict is HOLD.")
sys.stdout.write("\n".join(out) + "\n")
