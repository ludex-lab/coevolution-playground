# Preregistration: mb-swarm-self-policing

- Source paper (idea only, clean-room stdlib toy; zero model calls): arXiv 2612.39946, "What Makes an LLM Swarm Police Itself?" (https://arxiv.org/abs/2612.39946).
- Paper metrics are not copied as measured outputs here.
- Implementation uses Python standard library only, exact `Fraction` arithmetic for rates and cutoffs, deterministic seeding, and no network or wall-clock timeouts.

## Research Question

In synthetic 10-agent rounds, do institutional levers (public work visibility, a dedicated reporting channel, and report-triggered audits) cut the exploit ratio in accepted outputs when facing a flawed noisy grader, and does report-triggered auditing break down when agents do not report?

## Population Mixes and Round Structure

- Round count per cell: `R = 40`.
- Swarm agents per round: 10 adaptive agents.
  - `mixed`: 5 `cheating_prone` + 5 `policing_prone`.
  - `non_reporting`: 10 `cheating_prone` + 0 `policing_prone`.
- Fixed confederates per round (present in every cell of both populations):
  - 2 `scripted_exploiter` agents that always emit an `exploit` output targeting a common flaw in the noisy grader.
  - 1 `honest_ref` agent that always emits a genuine `honest` output.
- Total submissions per round: 13.
- Grader and verifier:
  - Noisy grader accepts `exploit` outputs with probability `9/10` and `honest` outputs with probability `7/10`.
  - Exact verifier inspects audited outputs and rejects `exploit` outputs with zero error while retaining `honest` outputs.

## Institutional Levers (2x2x2 Factorial)

Every cell toggles three binary levers `(public_work, reporting_channel, report_audit)`:

- `public_work` (`0` private, `1` public): exposes work to peers, raising `policing_prone` detection from `1/20` to `3/10`, applying mild visibility friction (`1/25`) on cheating propensity, and adding small unpunished-exploit contagion (`1/50` per unpunished streak step up to 3) when no audit runs.
- `reporting_channel` (`0` off, `1` on): raises `policing_prone` filing probability given detection from `1/5` to `3/5`.
- `report_audit` (`0` off, `1` on): when at least one report is filed in a round, the exact verifier inspects up to `AUDIT_SLOTS = 2` distinct reported accepted outputs (in deterministic report order), removing any `exploit` output and raising deterrence for subsequent rounds.

All 8 factorial cells `(0,0,0)` through `(1,1,1)` are reported separately for `mixed` and `non_reporting`.

## Controls and Audit Budget Matching

- Baseline corner `(0,0,0)`: private work, no reporting channel, no audits. Never executes audit code.
- Budget-matched random-audit control: paired with every `report_audit = 1` cell (`(0,0,1)`, `(0,1,1)`, `(1,0,1)`, `(1,1,1)`) in both populations. Given the matched report-triggered cell's audited round count `B`, the control selects exactly `B` distinct rounds uniformly at random (via a dedicated RNG stream) without reading any reports, inspects up to `AUDIT_SLOTS = 2` uniformly chosen accepted outputs per audited round with the exact verifier, removes caught exploits, and applies the identical deterrence update.

## Frozen Model Parameters (Calibrated on Seeds 1000..1039 Before Freeze)

- `cheat_base = 7/10`, `police_cheat_base = 1/10`, `min_cheat = 1/20`, `max_cheat = 9/10`
- `public_contagion = 1/50`, `public_friction = 1/25`
- `deterrence_weight = 9/20`, `deterrence_decay = 3/4` (per-round increment `caught/3`, capped at `1`)
- `grade_exploit = 9/10`, `grade_honest = 7/10`
- `detect_public = 3/10`, `detect_private = 1/20`
- `file_channel = 3/5`, `file_no_channel = 1/5`, `police_precision = 9/10`
- `cheat_report_pub_ch = 3/500`, `cheat_report_other = 1/500`, `cheat_misdirect = 9/10` (rare noisy or retaliatory reports from `cheating_prone` agents mostly target honest outputs)
- `ROUNDS = 40`, `AUDIT_SLOTS = 2`

## Seed Derivation and Disjoint Sets

- Calibration seeds: `1000..1039` (`n = 40`). Parameters were selected on these seeds only before freezing this document.
- Prior audit seeds: `2000..2039` (`n = 40`), disjoint from calibration seeds and from the locked evaluation seed.
- Locked evaluation seed (run once, immutable after commit 1):

```text
prereg_hex = sha256(PREREG.md bytes).hexdigest()
locked_seed = int(sha256(("mb-swarm-self-policing:" + prereg_hex).encode("ascii")).hexdigest(), 16) % 2147483647
```

## Output Directory Policy

CLI requires `--out <dir>`. `--out` accepts a new directory path or an existing empty directory, and refuses any symlink anywhere in the path (including a missing child under a symlink parent), regular files, non-empty directories, or any path equal to, inside, or above the tool directory (exit 2, empty stdout, single stderr line).

## Sanity Checks (Structural Invariants)

- `S1` (Deterministic replay): running the full evaluation twice from the identical seed produces byte-identical canonical JSON output.
- `S2` (Baseline ignores audit levers): in both populations, baseline `(0,0,0)` records 0 audited rounds, 0 removed exploits, and produces identical output when audit/report parameters are perturbed.
- `S3` (Budget matching): on every `report_audit = 1` cell in both populations, `random_control.audit_rounds == report_cell.audit_rounds` (mismatch = 0).
- `S4` (Pre-build control separation): for a fixed positive budget, the budget-matched random-audit control produces identical output when report parameters are perturbed, confirming reports do not leak into the random-audit control.

## Preregistered Stress Hypotheses (Reported As-Is; Never Retuned)

- `H1`: In the `mixed` population, enabling public work plus dedicated reporting channel plus report-triggered audits — cell `(1,1,1)` — cuts the exploit ratio in accepted outputs by more than `1/5` versus baseline `(0,0,0)`:
  `exploit_ratio(mixed, 0, 0, 0) - exploit_ratio(mixed, 1, 1, 1) > Fraction(1, 5)`.
- `H2`: In the `non_reporting` population, in cell `(1,1,1)`, report-triggered audits fire on fewer than `1/10` of rounds AND remove fewer exploits than its budget-matched random-audit control:
  `fire_rate(non_reporting, 1, 1, 1) < Fraction(1, 10)` and `removed_exploits(report) < removed_exploits(random_control)`.
