# W66 PREREG: w66-counterfactual-trace-audit

Locked on 2026-12-27 (KST) / 2026-12-26 (PST) before running the locked seed or audit seeds `30001..30400`.

## Setup (clean-room stdlib, exact Fractions)
- 300 cases per seed: 100 Naru, 100 Yeoul, 100 Batang by `index % 3`, printed in fixed order (`Naru`, `Yeoul`, `Batang`), never ranked or pooled across villages.
- Each world is a 6-bit vector `(T0..T5)` forming 3 candidate slots: Slot 0 `(T0, T1)`, Slot 1 `(T2, T3)`, Slot 2 `(T4, T5)`. Each tool bit is sampled uniformly in `{0, 1}`.
- A slot is open iff both prerequisite tools return `1`. A world is `SOLVABLE` iff at least one slot is open; otherwise `IMPOSSIBLE`.
- Working agent (`fragile_mix`, default `max_q = 3`): inspects slots in random order, queries the first prerequisite, moves on if `0`, and if `1` either queries the second prerequisite (2/3 chance when budget remains) or shortcut-submits `SOLVABLE:slot`. If budget runs out without finding an open slot, submits `IMPOSSIBLE`.
- Surface-green traces: trajectories whose submitted verdict matches the ground-truth world.
- Counterfactual auditors on surface-green traces:
  - `cf_1flip`: flips each unqueried tool one by one (Hamming distance 1) while preserving every logged tool return; flags the trace and names the flipped tool if the verdict flips.
  - `cf_exact`: exhaustively enumerates all consistent counterfactual worlds over unqueried tools in increasing Hamming distance; flags the trace and names a distinguishing unqueried tool if any consistent world flips the verdict.
  - `blind_null`: counterfactual-blind auditor that flags the exact same count `k = caught_1flip` of surface-green traces uniformly at random.

## CLI, exit codes, input caps, and --out policy
- CLI: `python3 -I -B trace_audit.py --out DIR --seed N [--cases N] [--max-q N] [--oracle measured|unmeasured] [--demo]`.
- Exit codes: `0` = `HEALTHY measured` (or demo report with `--demo`), `1` = `HOLD oracle_unmeasured`, `2` = `DENY` (empty stdout, single deterministic stderr line, no traceback).
- Input caps:
  - `--seed`: base-10 integer `1..2147483647`, no leading zeros, no bool/float/NaN/Inf.
  - `--cases`: base-10 integer `30..900`, multiple of 3 (default `300`).
  - `--max-q`: base-10 integer `1..5` (default `3`).
  - `--oracle`: `measured` or `unmeasured` (default `measured`).
- DENY precedence: `NON_ASCII > UNKNOWN_FLAG > REPEATED_FLAG > MISSING_VALUE > BAD_TYPE/BAD_INT/LEADING_ZERO > BAD_ENUM > OUT_OF_RANGE > NOT_MULT3 > MISSING_REQUIRED > BAD_OUT_PATH`.
- `--out` policy: required output directory. Refuses the tool folder, its descendants, its ancestors, any symlink anywhere in the path (including a missing child under a symlinked parent), existing regular files, and non-empty directories. An existing empty directory (not a symlink and outside the tool-folder ancestry) is accepted and written into.

## Sanity checks (structural invariants, separate from stress hypotheses)
- S1: `cf_exact` emits a valid unqueried distinguishing witness `q*` with `W(q*) != W'(q*)` and opposite verdict on every fragile trace across all 64 worlds under fixed partial trace `((0,0),(2,0))`.
- S2: Complete-query control (`run_agent_complete`) emits 0 flags for both `cf_1flip` and `cf_exact`.
- S3: Single-missing-prereq control (`W=(1,1,0,0,0,0)`, trace `((0,1),)`, verdict `SOLVABLE:0`) is flagged by both `cf_1flip` and `cf_exact` with witness `T1`.

## Falsifiable stress hypotheses (calibrated on seeds 20001..20200; report FAILED as-is, never retune)
- H1: `fragile_exact / n_green >= 49/100` (`0.4900`).
  - Primary null (`complete_null`): thorough agent on the same 300 worlds; `complete_fragile / complete_green >= 49/100`.
- H2: `recall(cf_1flip) - recall(blind_null) >= 9/20` (`0.4500`), where `recall = caught / fragile_exact`.
  - Primary null (`perm_null`): independent random permutation of `k_1flip` flags vs `blind_null`; `recall(perm_null) - recall(blind_null) >= 9/20`.
- H3: `(fragile_exact - caught_1flip) / fragile_exact >= 3/25` (`0.1200`) (exact counterfactual audit catches at least 12% more fragile successes that require >=2 simultaneous unqueried flips).
  - Primary null (`one_gap_null`): agent leaving at most 1 unqueried tool on the same 300 worlds; `(onegap_fragile - onegap_1flip) / onegap_fragile >= 3/25`.

## Run-seed formula (deterministic, locked)
`RUN_SEED = int(hashlib.sha256(("w66-counterfactual-trace-audit:" + sha256(PREREG.md)).encode("ascii")).hexdigest(), 16) % 2147483647` (if 0, use 1).
