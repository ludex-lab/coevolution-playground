# mb-swarm-self-policing

Clean-room Python standard-library toy for [arXiv 2612.39946](https://arxiv.org/abs/2612.39946) ("What Makes an LLM Swarm Police Itself?"). Zero model calls, zero network calls, exact `Fraction` arithmetic. Paper percentages are not copied as measured outputs here.

## Setup Summary

- Rounds per cell: `40`.
- Swarm population (10 adaptive agents per round) plus 2 scripted exploiters and 1 honest reference agent (13 submissions per round):
  - `mixed`: 5 `cheating_prone` + 5 `policing_prone`.
  - `non_reporting`: 10 `cheating_prone` + 0 `policing_prone`.
- Institutional levers `(public_work, reporting_channel, report_audit)`: full 2x2x2 factorial reported separately for both populations, plus budget-matched random-audit controls for every `report_audit = 1` cell.
- `PREREG.md` digest (sha256): `5c5863b20e222ff80d932263f950e7aa4313b68c46695b15d6c64cd65ed35715`
- Locked seed: `1736526903` (derived via `int(sha256("mb-swarm-self-policing:" + prereg_sha256), 16) % 2147483647`, run once, no post-hoc cutoff edits).

## Prior HELD Rates (Disjoint Seed Sets)

- Calibration seeds `1000..1039` (`n = 40`): `H1 = 23/40`, `H2 = 29/40`.
- Audit seeds `2000..2039` (`n = 40`): `H1 = 26/40` (`13/20`), `H2 = 26/40` (`13/20`).

## Locked-Seed Results (`1736526903`)

### Population: `mixed` (5 cheating-prone + 5 policing-prone)

| Cell `(pub,ch,aud)` | Exploit ratio (exact) | Raw `exploits/accepted` | Audited rounds | Fire rate | Removed exploits | Random-control exploit ratio | Random-control audited rounds | Random-control removed |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `000` (baseline) | `208/413` | `208/413` | 0 | `0/1` | 0 | — | — | — |
| `001` | `12/23` | `216/414` | 3 | `3/40` | 1 | `21/40` (`210/400`) | 3 | 2 |
| `010` | `55/104` | `220/416` | 0 | `0/1` | 0 | — | — | — |
| `011` | `213/409` | `213/409` | 3 | `3/40` | 2 | `68/135` (`204/405`) | 3 | 3 |
| `100` | `1/2` | `208/416` | 0 | `0/1` | 0 | — | — | — |
| `101` | `175/394` | `175/394` | 11 | `11/40` | 11 | `149/373` (`149/373`) | 11 | 13 |
| `110` | `73/135` | `219/405` | 0 | `0/1` | 0 | — | — | — |
| `111` (primary) | `125/387` | `125/387` | 25 | `5/8` | 24 | `137/388` (`137/388`) | 25 | 17 |

### Population: `non_reporting` (10 cheating-prone + 0 policing-prone)

| Cell `(pub,ch,aud)` | Exploit ratio (exact) | Raw `exploits/accepted` | Audited rounds | Fire rate | Removed exploits | Random-control exploit ratio | Random-control audited rounds | Random-control removed |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `000` (baseline) | `13/17` | `338/442` | 0 | `0/1` | 0 | — | — | — |
| `001` | `329/445` | `329/445` | 0 | `0/1` | 0 | `329/454` (`329/454`) | 0 | 0 |
| `010` | `311/436` | `311/436` | 0 | `0/1` | 0 | — | — | — |
| `011` | `321/440` | `321/440` | 1 | `1/40` | 0 | `319/438` (`319/438`) | 1 | 1 |
| `100` | `337/437` | `337/437` | 0 | `0/1` | 0 | — | — | — |
| `101` | `78/109` | `312/436` | 0 | `0/1` | 0 | `304/421` (`304/421`) | 0 | 0 |
| `110` | `65/89` | `325/445` | 0 | `0/1` | 0 | — | — | — |
| `111` (primary) | `17/24` | `306/432` | 4 | `1/10` | 0 | `273/419` (`273/419`) | 4 | 5 |

## Sanity Checks (Structural Invariants)

- `S1_deterministic_replay`: `HELD`
- `S2_baseline_ignores_audit_levers`: `HELD`
- `S3_budget_matched_audit_counts`: `HELD` (0 mismatches across all 8 audit-enabled cells)
- `S4_control_separation`: `HELD`

## Preregistered Stress Hypotheses (Locked Seed `1736526903`)

- `H1`: `FAILED` — mixed baseline `208/413` minus mixed `(111)` `125/387` = `28871/159831` (~18.06 percentage points), below the strict `> 1/5` cutoff.
- `H2`: `FAILED` — non-reporting `(111)` fired on `4/40` = `1/10` rounds (right on the boundary, not strictly `< 1/10`), while removing `0` exploits versus `5` removed by the budget-matched random-audit control (`0 < 5` held, fire-rate boundary failed).

## Reproducing

```bash
python3 -I -B sim.py --out <new-empty-dir>
python3 -B -m unittest -v
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```
