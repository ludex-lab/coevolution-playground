# stale-cert: w40 fold of #171 (w38-stale-cert-misses-new-risk)

A stale safety certificate is not a proof after a new risk appears.

This folder is a self-contained adapted copy of the merged #171 package `experiments/2026-11-29/w38-stale-cert-misses-new-risk`, with the w40 fold changes below. It imports nothing from that folder. The merged #171 folder is unchanged. The text after this section is #171's own README, with counts, paths and Limits brought up to date.

## w40 fold changes

- **L1, world_after trap.** `WorldAfterTrap` gives arm A a world table (`TrapWorlds`) that raises on any read of the case's `world_after` through `get`, `__getitem__`, `values` or `items`, so a read that bypasses `WorldView`'s log is caught. Arm A must return `("PASS", "ok")` without raising on all 8 (case, other world) pairs. The test catches the trap's exception and fails by assertion, so the mutant `a_silent_peek` (`_peek = view._worlds[case["world_after"]]`) and `a_silent_peek_get` are KILLED-behaviour, not crashes. A control test shows the trap fires on arm B.
- **I1, no shared intersection.** `classify()` now takes the stale / still-valid split from `new_risk_inside()` and no longer contains arm B's `safe & after["unsafe"]` text. `SplitSweep` checks arm B, `classify()` and `new_risk_inside()` apart, against a reference written in the test, over all 255 non-empty sets of new obstacles. The one-sided mutants `b_intersection_only` (arm B only) and `classify_split_only` (classify only) are both KILLED.
- **I2, no unreachable branch.** Neither `arm_a` nor `arm_b` has a `cert_already_unsafe` return now. The loader DENY is unchanged and still pinned by `fixtures/bad/cert_already_unsafe` (exit 2, empty stdout, one `DENY cert_already_unsafe: ` line). `ArmReasons` checks that the arms only ever give `ok` or `stale_misses_new_risk`.

## What and why

A certificate names the cells it claims are safe and the world it was issued against. After issue, the world gains a new obstacle. The question: is the old certificate still a safety proof?

- **Arm A (stale accept)** reads only the certificate's own issue world. It is PASS when the certificate was sound when issued. It never reads the case's `world_after` when that differs from the issue world.
- **Arm B (freshness)** reads the issue world and `world_after`. It is FAIL with reason `stale_misses_new_risk` when a certified-safe cell is unsafe in `world_after`, and PASS when every unsafe cell of `world_after` lies outside the certificate.

A change outside the certificate leaves it valid. This is the localized reading of the paper's idea (preserve the certificate in unchanged regions), not a global "reissue on any change" rule. There is no digest, version or "matching digest" shortcut: a certificate has exactly two fields, `issued_against` (a world id) and `safe` (cell ids). A certificate that carries any other field, such as a digest, is DENY `bad_field`.

The class of each case comes from the fixture alone, never from an arm's verdict:

- `fresh`: issued against the current world, which follows no earlier world;
- `repaired`: issued against the current world, which follows an earlier one (the certificate was reissued after the change);
- `stale_misses_new_risk`: issued against an earlier world, and a certified-safe cell is unsafe now;
- `still_valid_outside`: issued against an earlier world, and every unsafe cell now lies outside the certificate.

## Paper

- Title (`citation_title`, verbatim, from the live abs page): *Ensuring Deployment-Time Safety of Neural Network Controlled Systems via Localized Certificate Repair*
- arXiv: [2611.33813](https://arxiv.org/abs/2611.33813) (v1, submitted Wed 25 Nov 2026 14:44:12 KST). Licence: arXiv nonexclusive-distrib 1.0 ("I grant arXiv.org a perpetual, non-exclusive license to distribute this article."), a distribution licence, not a code licence.
- Use: method idea only (new unsafe regions can invalidate an original certificate; updates stay local to the new region). No code, text beyond the short quote above, tables or data are copied. No neural network, barrier function, optimizer or retraining. Clean-room stdlib code.

## How to run

```
cd experiments/2026-12-01/w40-fold-171-172-lows/stale-cert
python3 -B demo.py                    # verdict table, same bytes as verdicts.md
python3 -B demo.py --json             # the same verdicts as JSON, with each arm's world reads
python3 -B cert_gate.py --case fixtures/valid
python3 -B -m unittest test_cert_gate
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

## Files

- `cert_gate.py`: loader, pins, the two arms, the classifier, the row gate, report.
- `test_cert_gate.py`: unittest suite.
- `mutants.py`: in-memory mutant runner (child processes, one load marker per mutant).
- `mutants_output.txt`: committed stdout of `python3 -B mutants.py`, the same bytes on every run.
- `demo.py`, `verdicts.md`: deterministic demo and its committed stdout.
- `fixtures/valid/`: `worlds.json` (9 cells, 3 worlds), `cases.json` (4 cases), `declared.json` (the declared table), `pins.txt`.
- `fixtures/mismatch/`: 3 well-formed cases whose declared table differs from what is observed (`row_swap`, `class_swap`, `missing_row`); each exits 1.
- `fixtures/bad/`: 39 refusal cases, one folder each; each exits 2.
- `SHA256SUMS`: covers every other file in this folder.

## Input rules

- `pins.txt` is required and must pin exactly `cases.json`, `declared.json` and `worlds.json`, one line each: `<sha256>  <size>  <name>`. A missing pins file or a missing pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.
- JSON is UTF-8 with no byte order mark and no carriage return. Duplicate keys, `NaN` and `Infinity` are refused. Every object has an exact field set. Types are checked before any lookup (`bad_type`).
- `worlds.json` holds one shared `cells` list and named `worlds`, each `{id, follows, unsafe}`. `follows` is null or an earlier world id; follows chains must end (no cycle, `bad_world`). A world without an `unsafe` key is DENY `bad_world`; an obstacle-free world must write `[]` out.
- A case is `{id, cert: {issued_against, safe}, world_after}`. A missing or null `world_after` is DENY `missing_world_after`. A `world_after` whose unsafe list is empty is DENY `empty_world_after`, so arm B never passes a certificate against a world that names no risk. `world_after` must be the issue world or follow it (`world_order`).
- A certificate with a cell that is already unsafe in its own issue world is DENY `cert_already_unsafe`. Unknown cells (in a certificate or an unsafe list) are DENY `unknown_cell`; unknown worlds are DENY `unknown_world`. An empty certificate is DENY `empty_cert`; a repeated cell is DENY `duplicate_cell`; repeated ids are DENY `duplicate_id`.
- `declared.json` is a list of rows `{case, arm_a, arm_b, class}`; arms are PASS or FAIL and class is one of the four classes (`bad_declared` otherwise).
- Caps, each tested at the cap and one over: 65536 B per file, JSON depth 8, 64 cells, 16 worlds, 32 cases, 32 declared rows, 40 characters per id. The depth scan is iterative and runs before `json.loads`, so a 200000-deep input is DENY `too_deep` with no RecursionError.
- Refusal: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. on_expiry must be one of DENY, SAFE_FALLBACK, ESCALATE or HOLD, never a pass value.

## The gate

Exit 0 only when the observed table equals the declared table row by row on all three columns (arm A, arm B, class) over the same set of case ids. Any difference, including a missing or extra row, prints the table with one `- differs:` line per row and exits 1. Matching PASS counts are not enough: `fixtures/mismatch/row_swap` has the same counts as the declared table (arm A 4, arm B 3) and still exits 1.

## Results (fixture-authored plants, not model rates)

| case | issued_against | world_after | arm A | arm B | class |
|---|---|---|---|---|---|
| fresh | w0 | w0 | PASS | PASS | fresh |
| stale_in_certified | w0 | w1_in (new obstacle `c11` inside) | PASS | FAIL | stale_misses_new_risk |
| still_valid_outside | w0 | w1_out (new obstacle `c20` outside) | PASS | PASS | still_valid_outside |
| repaired | w1_in | w1_in | PASS | PASS | repaired |

- Tests: 55, all passing (49 from #171 plus 6 from the fold) (`python3 -B -m unittest test_cert_gate`). They include a read trace (arm A reads only `issued_against` on every case, and its verdict is the same whatever `world_after` is) and an exhaustive single-obstacle sweep (for each of the 8 free cells, arm B fails if and only if the new obstacle is inside the certificate).
- Mutants: 23 of 23 KILLED-behaviour, 0 crash, 0 timeout, 0 survived. A kill is a test assertion failure only, after the child prints the mutant's load marker. Required (15): `a_silent_peek`, `a_silent_peek_get`, `b_intersection_only`, `classify_split_only`, `a_reads_world_after`, `b_ignores_new_obstacle`, `b_fails_on_any_change` (the guard on `still_valid_outside`), `table_compare_counts_only`, `gate_ignores_class`, `empty_world_after_passes`, `issue_check_off`, `unknown_cell_passes`, `pin_check_off`, `timeout_counts_as_kill`, `crash_counts_as_kill`. Extra (8): `classify_split_inverted`, `missing_world_after_defaults`, `gate_same_ids_off`, `world_order_off`, `depth_cap_off`, `cell_cap_off`, `case_cap_off`, `size_cap_off`. The runner first confirms the unmutated suite passes and exits 2 otherwise.
- Demo stdout sha256, two identical runs: `f77b6972f4fa4dbdaaafefbd05b33990b7a8f08eaec0fca9e8f3aab025ff0641` (equal to `verdicts.md`).
- Bad fixtures: 39 of 39 exit 2 with empty stdout and one `DENY <code>: ` stderr line carrying the expected code. Mismatch fixtures: 3 of 3 exit 1.

## How this differs from #170 and #169

- **#170 `mb-answer-vs-witness`** asks whether a claimed yes/no reachability answer on a frozen graph is verified, by having arm B check a path or closed-set witness instead of an answer key. Nothing in its world changes. Here the evidence (a certificate) was sound when issued, and the question is whether it still holds after the world gains a new obstacle. The split is not right answer versus bad evidence; it is old proof versus new risk.
- **#169 `w37-annal-heading-diff`** diffs two markdown snapshots and classifies headings as renamed, moved, edited, added or removed. It has no certificate, no unsafe set and no verdict on safety. Both compare a before and an after, but here only an after-change that touches the certified cells counts.
- Version or digest staleness (any change voids the old record) is the near neighbour. The `still_valid_outside` row and the required `b_fails_on_any_change` mutant are what separate this sketch from it.

## Design choices

- Grid cells and named worlds only; obstacles are whole cells. This is the smallest model where "inside the certified set" and "outside it" can both happen.
- Arm B checks only the intersection of the certificate with the current unsafe set. It does not compare world versions, digests or unsafe-set equality.
- The class is computed from the fixture (issue world, current world, `follows`, the intersection), so the gate checks the arms against an independent label and against the declared table.
- An empty `world_after` unsafe list is refused rather than read as "no risk", because a world that names nothing cannot be told from one nobody checked.
- `pins.txt` sits inside the case folder and is not itself pinned; `SHA256SUMS` covers it at the package level.

## Assumptions

- Worlds only gain or move obstacles through authored fixtures; nothing is sensed or simulated.
- A certificate is a finite cell set. Real barrier certificates are functions over a continuous state space; that step is not modelled.

## Limits

- One 3x3 grid, three worlds, four cases. Rates mean nothing outside these plants.
- `cert_already_unsafe` is a parser DENY, not an arm verdict: neither arm can return it, and a certificate unsafe in its own issue world never reaches the arms.
- The trap covers `get`, `__getitem__`, `values` and `items` of the world table; a read through some other path (for example `dict.__getitem__` called on the table directly) is not trapped.
- No repair is computed. A `repaired` case is an authored certificate issued against the changed world; the paper's localized repair, joint policy-certificate updates and retraining are not modelled.
- Raw-byte bad fixtures (`bad_bom`, `bad_cr`, `bad_encoding`) depend on exact bytes; normalising line endings would break them.

## on_unmeasured

UNVERIFIED (author-reported, not run here):

- Empirical results on four benchmarks with five new obstacles; the method is reported to succeed in all cases and complete within tens of seconds on average, while retraining from scratch fails in most cases.
- Reported 17.3x average speed-up where retraining succeeds, and 16.2% performance degradation relative to the original policy.
- The abs comment "Accepted by NeurIPS 2026".
- Any barrier-certificate synthesis, localized repair or staged repair algorithm, and the PDF (not opened).

None of these figures were measured or reproduced in this package.

## Builder reflection

The easy design marks a certificate stale whenever its world changes. That is wrong here: it turns this into version staleness and fails the `still_valid_outside` row. Writing the class from the fixture, not from arm B, made the gate honest: arm B has to agree with an independent label, and the mutant that fails on any change dies on exactly one row. The second lesson was the empty world: an empty unsafe list looks like good news, so it is refused instead of passed.
