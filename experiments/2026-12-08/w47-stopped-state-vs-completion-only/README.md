# w47-stopped-state-vs-completion-only

Morning Brief 2026-12-08 (verification tie-break). Idea only from arXiv [2612.06816](https://arxiv.org/abs/2612.06816), *Same Runs, Different Winner: Step-Limit Leaderboards Can Pick the Wrong Coding Agent* (CC BY 4.0). This is a clean-room sketch of the idea, not a reproduction: every trace here is SYNTHETIC, the agents are invented, and no figure, number or data from the paper is used.

**Question.** A leaderboard often reads a step limit k off long runs and counts a task as solved only when the agent submitted passing code by step k (completion-only). A budget-limited deployment instead gets whatever the workspace holds when the run is stopped (stopped-state). Over the same runs, can the two scorers name different winners, and does a read-off from long runs equal what runs that really stopped at k leave behind?

## Files

| file | role |
|---|---|
| `stopped.py` | loader, both scorers, winner and flip status, declared-table check, read-off check, CLI |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `test_stopped.py` | unittest suite (34 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 22 mutants plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `fixtures/plant/` | traces where lark submits early and moss rarely submits but leaves passing code; the declared table, and two tables with one deliberate error each |
| `fixtures/control/` | traces where both agents mostly submit; declared table with no flip |
| `fixtures/boundary/` | submits at steps 12 and 13; short traces for k past the last step |
| `fixtures/readoff/` | traces that really stopped at k=30, three planted differences; `planted.json` is read by the tests only |
| `fixtures/violation/` | the workspace changes after a submit |
| `fixtures/deny/` | 36 bad-input cases (exit 2); the directory name is `<code>__<variant>` |
| `fixtures/README.md` | the SYNTHETIC label |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file |

## Inputs

`TRACES.json`: `{"synthetic": true, "note": str, "agents": {agent: {task: [record, ...]}}}`. A record is exactly `{"step": int, "workspace_passes": bool, "submitted": bool}`. Steps run 1..n with no gap, and every agent has the same task ids. After the first submit the workspace is frozen: every later record must repeat its `workspace_passes`.

`EXPECTED.json`: `{"synthetic": true, "note": str, "rows": [{"k", "completion_only": {agent: n}, "stopped_state": {agent: n}, "status"}]}`, written by hand before the tool ran.

`REAL.json`: `{"synthetic": true, "note": str, "k": int, "tolerance_tasks": int (optional, default 0), "agents": {...}}`, the traces of runs that really stopped at k (no trace longer than k).

## Rules

- `completion_only(k)`: a task is solved iff some record at step <= k has `submitted` and `workspace_passes`. A submit exactly at step k counts; one at k+1 does not.
- `stopped_state(k)`: a task is solved iff `workspace_passes` holds at the record for step `min(k, last_step)`. For k past the last step, the last record is read.
- Per k, each scorer's score is the number of solved tasks per agent, and its winner is the unique top agent, or `TIE`.
- Status: `TIE` when either winner is `TIE` (a tie is never a flip), `WINNER_FLIP` when the two winners differ, `SAME` otherwise. The check compares winners, not scores.
- Invariant: with a frozen workspace, `completion_only(k) <= stopped_state(k)` for every agent. A change after a submit is refused as `DENY frozen_violated`, never scored; the invariant is also checked on every score (`DENY invariant_violated`).
- Read-off: for every task, `stopped_state(k)` on the long trace is compared with the outcome of the run that really stopped at k. Differing tasks are flagged one per line.

## Exits

| command | result | exit |
|---|---|---|
| `score` | every declared row equals the observed one (`result=MATCH`) | 0 |
| `score` | any row differs (`MISMATCH` lines, `result=MISMATCH`) | 1 |
| `readoff` | `READ_OFF_MATCHES` (no flags) or `READ_OFF_WITHIN_TOLERANCE` (flags <= tolerance_tasks) | 0 |
| `readoff` | `READ_OFF_DIVERGES` (flags > tolerance_tasks) | 1 |
| either | malformed input: empty stdout, exactly one stderr line `DENY <code>: <detail>` | 2 |

DENY codes: `missing_input`, `bad_json`, `oversized` (over 131072 bytes), `unknown_key`, `missing_key`, `bad_type`, `bad_step`, `bad_k`, `bad_value`, `task_mismatch`, `agent_mismatch`, `frozen_violated`, `invariant_violated`, `timeout`. `TIMEOUT={"seconds":60,"on_expiry":"DENY"}`; DENY is the only `on_expiry` value.

## Result on the synthetic plant

At k=30, completion-only gives lark 6 and moss 1 (winner lark), stopped-state gives lark 6 and moss 7 (winner moss): `WINNER_FLIP`. At k=29 stopped-state is 6 to 6, reported as `TIE`, not a flip. The control set has no flip at any tested k. The read-off at k=30 flags exactly `lark/t08`, `moss/t05` and `moss/t07`.

## How to run (from this folder)

```
python3 -B stopped.py score fixtures/plant/traces.json fixtures/plant/expected.json
python3 -B stopped.py readoff fixtures/plant/traces.json fixtures/readoff/real_k30.json
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-08/w47-stopped-state-vs-completion-only/run_tests.sh` runs everything and exits 0.

## Limits

- Synthetic traces only, not real agent runs. The agent names (lark, moss, fern, wren, kite) are invented.
- Nothing from the paper's figures, tables or data is reproduced; its numbers are author-reported and were not re-run here. The paper's trace data is not linked from the abs and was not used.
- It does not claim which real agent wins under either scorer, or that any real leaderboard picks the wrong agent.
- One trace per task and agent; there is no voting or aggregation across runs or judges.
- Distinct from #185 stop-is-not-finality (a stop request as a handoff, not grading what a stopped run leaves), and from #180, #182, #184 and #188.
