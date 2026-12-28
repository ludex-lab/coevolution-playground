# w66-counterfactual-trace-audit

Clean-room Python stdlib counterfactual unqueried-tool trace auditor (Wave 66, track: 검증).
Idea only from [arXiv 2612.40487](https://arxiv.org/abs/2612.40487); no paper code, data, or figures used. Toy only, not a paper reproduction.

## Locked-seed summary
- `PREREG.md` digest (sha256): `dd6fc9fc2cd8c0830f37a318e2405467063fbd20f7f2d0cb0497294f42924683`
- Seed formula: `int(sha256("w66-counterfactual-trace-audit:" + sha256(PREREG.md)), 16) % 2147483647` = `1740272446`
- Run: `cases=300`, `max_q=3`, `green=214`, `fragile_exact=116`, `caught_1flip=101`, `blind_hits=52`, `twoflip_only=15`
- Structural sanity checks: `S1=OK`, `S2=OK`, `S3=OK`
- Falsifiable stress hypotheses (reported as measured, no post-hoc retuning):
  - `H1`: `58/107` (`0.5421`) vs threshold `49/100` — **HELD** (`complete_null=0`)
  - `H2`: `49/116` (`0.4224`) vs threshold `9/20` — **FAILED** (`perm_null=3/58`)
  - `H3`: `15/116` (`0.1293`) vs threshold `3/25` — **HELD** (`one_gap_null=0`)
- Villages (fixed order, never ranked or pooled):
  - `Naru`: `cases=100`, `green=72`, `fragile=43`, `caught_1flip=35`, `twoflip_only=8`, `blind=16`
  - `Yeoul`: `cases=100`, `green=74`, `fragile=38`, `caught_1flip=35`, `twoflip_only=3`, `blind=18`
  - `Batang`: `cases=100`, `green=68`, `fragile=35`, `caught_1flip=31`, `twoflip_only=4`, `blind=18`
- Informativeness splits:
  - Calibration (`20001..20200`, `n=200`): `S1=200/200`, `S2=200/200`, `S3=200/200`; `H1=98/200` vs `0/200`, `H2=95/200` vs `0/200`, `H3=91/200` vs `0/200`
  - Audit (`30001..30400`, `n=400`, `audit.out`): `S1=400/400`, `S2=400/400`, `S3=400/400`; `H1=166/400` vs `0/400`, `H2=225/400` vs `0/400`, `H3=161/400` vs `0/400`

## CLI and `--out` policy
```
python3 -I -B trace_audit.py --out DIR --seed N [--cases N] [--max-q N] [--oracle measured|unmeasured] [--demo]
```
- Exit `0`: `HEALTHY measured` (or full report on `--demo`).
- Exit `1`: `HOLD oracle_unmeasured`.
- Exit `2`: `DENY` with empty stdout and one deterministic stderr line (no traceback).
- `--out` refuses the tool folder, its descendants, its ancestors, any symlink anywhere in the path (including a missing child under a symlinked parent), existing files, and non-empty directories. An existing empty directory (not a symlink and outside tool-folder ancestry) is accepted and written into.

## Checks
- Unit tests: `python3 -I -B -m unittest discover -s . -p "test_*.py" -v`
- Fixtures: `python3 -I -B check_fixtures.py`
- Mutant gauntlet: `python3 -I -B mutant_gauntlet.py`
- Commit order & tamper guard: `python3 -I -B commit_order_check.py`
- Checksums: `sha256sum -c SHA256SUMS`
