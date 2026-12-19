# w60-prereg-informativeness-gate

Lab Dig 2 W60 Top build: a stdlib informativeness gate for preregistered decision rules, point rates only.
Status: preregistration frozen for Stamp A. No Ork receipt, no seed, no Stamp B and no build run exist yet. No results are reported here.

- Preregistration: `PREREG.md` (prereg id W60-P1), sha256 a881bbbe8ff2bc11f0d9ab356bc35b0870f0ac7f6d38aa4cf7a2446d785f1bbd
- Placeholder gate input before Stamp B: `prereg_gate_input.json` (params.seed = 0)
- Stamp A: `STAMP-A.txt`, the manifest of this folder by the B20 rule (`treehash.py`). It contains no seed.

## Prereg ids of this experiment
- W60-P1 active

## Receipt inventory
No receipt yet. Each receipt Ork writes is listed as
`receipt <name> stamp-a-sha256:<hex> outcome:<accepted | seed_collision | stamp_a_resubmitted | invalid> reason:<text>`.
After Stamp A, this folder stays frozen and the receipt inventory is recorded in `experiments/2026-12-17/README.md`.

## Earlier W60 H1
H1 FAILED stays reported exactly. The prereg stated P(H1 HELD | working) ~0.744136, which assumes an exact pilot;
the actual value is ≈ 0.47 (two-stage ~0.466167), below power_floor 1/2; this FAILED is not strong evidence of miscalibration.

mtime and git order are not timing evidence.
