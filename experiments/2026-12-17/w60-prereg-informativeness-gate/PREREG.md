# W60 preregistration: w60-prereg-informativeness-gate (Top, prereg id W60-P1)

Written before Stamp A, before any Ork receipt, before any seed exists and before any build run.
Scope: Top only; the repeat-audit floor item is on hold and is not part of this build.
Clean-room, stdlib only, synthetic inputs only. Ideas only from arXiv 2612.15554 and arXiv 2608.15286; no paper text, code or figures.

## What is built
- `gate.py`: one-stage informativeness gate (from the v3 prototype, 24-digit rational grammar, BIT_BUDGET 40820), with the lab bounds
  and the lab used-seed list pinned in source (FIX-3). An input bound looser than a lab bound gives DENY `bounds_too_loose`.
  Used seeds = lab list (#208: 20261217, 51720361, 8112026; W59: 1..200; W60: 762603805, 567537668) union the input list.
  A rate written as an interval gives DENY `interval_unsupported`.
- `twostage.py`: two-stage mode (from the v5 prototype): point rates only; any rate string starting with `[` gives DENY
  `interval_unsupported`; scenario structure checked (DENY `scenario_mismatch`); two-stage BIT_BUDGET 1503186.
- `treehash.py`: Stamp A manifest rule (B20) with root `ORK-RECEIPT-NNN.txt` excluded (X12) and bad names refused (X13).
- `receipt_check.py`: receipt, seed and prereg-id rules; names `ORK-RECEIPT-NNN.txt`, NNN 001-999, regular files only (X18);
  Ork's experiment record is read from an external `--ork-record` file, not from a copy in the case (X19).
- `run_tests.sh` and `tests/proof_rows.py`: build conformance test suite covering DONE-WHEN X01-X09, R5 X10-X13 and X15-X20, Y01-Y05
  (X14 not applicable). Every run uses `python3 -I -B` and writes scratch outputs only under a new empty `--out` folder outside
  the experiment folder and outside `work/`, removed explicitly.
- `work/`: byte-identical copies of all research `work/` files (including `work/soft/` and `work/banned_stems.txt`).

## Hypotheses and decision rules (fixed here)
- K1 (two-stage parity): the build `twostage.py` gives byte-identical stdout or stderr and the same exit code as the pinned v5 outputs
  on all 98 `work/fixtures_v5` files. K1 HELD iff 98/98.
- K2 (interval refusal): f51a, f51b, f51e, iv1-iv8 give exit 2 and `DENY interval_unsupported`; f51c and f51d give exit 1 and
  `ESCALATE refuse_uninformative`. K2 HELD iff all 13 are as stated.
- K3 (one-stage FIX-3): with the lab used-seed list pinned in source, the one-stage v1 fixtures whose seed is the lab seed 762603805
  give `ESCALATE seed_not_fresh`, except where expiry comes first. Every printed probability equals the pinned v1 output.
  An input bound looser than a lab bound gives DENY `bounds_too_loose`. K3 HELD iff all of these hold.
- K4 (receipts): the v5 receipt cases r01-r10, with Ork's record supplied through `--ork-record`, give the Y04 verdicts:
  r01 and r08 ACCEPT; r02, r03 receipt_invalid; r04 stamp_a_resubmitted; r05 receipt_inventory_mismatch; r06 seed_collision;
  r07, r09 stamp_b_mismatch; r10 prereg_mismatch. K4 HELD iff 10/10.
- K5 (Stamp A rule): `treehash.py` on `work/tree_example_v4` gives exactly `work/tree_example_v4_manifest.txt`
  (tree hash d620ac35e6de7b754c73fb9d008cddc1e59a0eb92624943fe697a1abeba61a26). K5 HELD iff byte-identical.
- The build is reported as is: any FAILED hypothesis stays FAILED.

## Informativeness of this preregistration (stated before the run)
K1-K5 are deterministic conformance checks of fixed code on fixed fixtures. Given a correct implementation their outcome is fixed
before the run, so P(HELD | correct implementation) is 1 and there is no chance arm. They can FAIL only through an implementation
error, so they are conformance checks, not evidence about a statistical claim. No random draw is part of K1-K5.
This repeats the predictable-result weakness recorded for the earlier preregistrations; it is stated here rather than hidden.
The earlier W60 H1 stays reported as FAILED: the prereg stated P(H1 HELD | working) ~0.744136, which assumes an exact pilot;
the actual value is ≈ 0.47 (two-stage ~0.466167), below power_floor 1/2; this FAILED is not strong evidence of miscalibration.

## Placeholder seed (FIX-R3-7)
`prereg_gate_input.json` is the W60 H1 two-stage regression design with params.seed = 0 as the placeholder.
The placeholder run gives: ESCALATE refuse_uninformative; H1a working ~0.733069; H1b working ~0.635912; rule working ~0.466167
status=underpowered; seed=0 fresh=yes. Seed 0 is not in the lab used-seed list, so this freshness line is not a claim about the run seed.
After Stamp B the same input is re-run with the Stamp B seed, and only the freshness line may change.
The label seeds 424243 and 4242 are not used as run seeds.

## Seed and receipt order
Stamp A (`STAMP-A.txt`) is the manifest of this folder and contains no seed. Its sha256 goes to Ork before any seed exists.
After Stamp A, no file inside this experiment folder changes, including `README.md`. The B24 receipt inventory is recorded in the
day README (`experiments/2026-12-17/README.md`), outside the stamp. Ork writes `ORK-RECEIPT-001.txt` outside this folder.
The seed is derived from the Stamp A hash and the token of the lowest-numbered receipt. Stamp B is written and sent to Ork before the run.
No receipt is written by the builder.

## Timing
mtime and git order are not timing evidence.

## Pinned files (sha256)
- gate.py 67b8145fe2e8a11e51c8059dbf4f02616d77e416252b178212d7c9d171771b80
- twostage.py 710ff77f771564a243607c0c6898f1cd1d22a4ff1043be34d2c52d1a018d83af
- treehash.py 97cd09243ac2e218b05a2f160d9bca22d4461300f95ff850b261b2f3272abffd
- receipt_check.py 00b44529d5b45e8fa63521a9b88bc80a9956d7a4bf90e100529bd0e6350eb6b7
- prereg_gate_input.json a9e89b07300d4975ff227792e1c41d190d089f2894cb2268a719c03302e86780
- run_tests.sh 3156ef705accd3d4ae0806f4a5312ef5253b2a6990c38a1da672ade72a0ed930
- tests/proof_rows.py 9f77e525e87b64d3c0ea71635d426e38588b981e8e1f09c13be0f445f74d4200
- work/banned_stems.txt c2d6d374802ecf2eb673d15ef178892070375b71ceac43ae5982311962114a61
