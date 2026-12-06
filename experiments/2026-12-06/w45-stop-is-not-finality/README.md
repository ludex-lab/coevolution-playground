# w45-stop-is-not-finality

Lab Dig 2 Wave45, 2026-12-06. Attribution: arXiv [2612.04862v1](https://arxiv.org/abs/2612.04862) "Quietus: Detecting False Finality in DMA Buffer Reclamation" (Narang, Reagen), CC BY 4.0; clean-room method transfer only, no code copied (the paper lists no repository).

**Claim tested.** A handoff whose only evidence is "a stop was requested" or "one completion arrived" can still be unsafe: an earlier owner's operation (queued work, a pending callback, a deferred copyback) may still reach the resource. Arm A passes on that signal. Arm B builds the previous owner's set of unretired operations at the handoff, using only the guarantees a provider has declared, and refuses (FAIL) or escalates (ESCALATE) instead.

Two short quotes from the abstract (exact substrings of the saved abs page): "drivers often release or reuse buffers right after requesting a stop or observing a single completion event"; "We call this failure false finality, and catching it requires tracking operations across execution contexts while accounting for the actual retirement guarantees of the underlying DMA provider."

All fixtures are SYNTHETIC event traces (op names like `op1`, owners like `owner2`). Stdlib Python only; no network, no model calls.

## Files

| file | role |
|---|---|
| `finality_gate.py` | strict loader, arm A, arm B, row-by-row gate, CLI |
| `oracle.py` | separate per-op state machine; plant check and exhaustive sweep |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `test_finality_gate.py` | unittest suite (30 tests) |
| `mutants.py` | in-memory mutation runner (15 required mutants plus an unmutated control) |
| `cases.json`, `declared.json` | plants q1-q10 and their declared table |
| `fixtures/valid/edges/` | 7 more valid cases (exit 0) |
| `fixtures/mismatch/` | 8 declared tables that are wrong on purpose (exit 1), paired with `cases.json` |
| `fixtures/deny/` | 28 malformed inputs (exit 2); the directory name is `<code>__<variant>` |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file |

## Model

**Case** `{id, provider, events}`. `events` is an ordered list over one resource: `submit(op)`, `stop_requested`, `complete(op)`, `callback_queued(op)`, `callback_done(op)`, `copyback_deferred(op)`, `copyback_done(op)`, `barrier`, `handoff(owner)`. Exactly one `handoff`. Ops submitted after the handoff belong to the new owner and are never counted against the old one.

**Provider table** (booleans only): `stop_retires_queued`, `completion_retires_callbacks`, `completion_retires_copybacks`, `barrier_retires_all`. An undeclared key is unknown, never true.

**Arm A (signal only).** PASS `signalled` when a `stop_requested` or at least one `complete` comes before the handoff; else FAIL `no_signal`.

**Arm B (authority-set finality).** At the handoff, each op the previous owner submitted has up to three parts: execution (from `submit`), a callback (from `callback_queued`) and a copyback (from `copyback_deferred`). A part is retired by its own done event before the handoff (`complete`, `callback_done`, `copyback_done`) or by a mechanism whose declared value is true: a later `stop_requested` with `stop_retires_queued` (execution part only), a later `barrier` with `barrier_retires_all` (any part), or the op's `complete` with `completion_retires_callbacks` / `completion_retires_copybacks`. If no mechanism is true and one is undeclared, the part is unknown. Any op with an open part gives FAIL `false_finality` (ops listed); otherwise any op with an unknown part gives ESCALATE `guarantee_unknown` (ops listed); otherwise PASS `retired`. FAIL wins over ESCALATE. ESCALATE is never a pass. HOLD is not used anywhere in this gate; if it were ever added, it would not be a success.

## Plants (`cases.json`)

| case | before handoff | arm A | arm B |
|---|---|---|---|
| q1 `stop_with_queued` | 2 ops, stop, `stop_retires_queued=false` | PASS | FAIL false_finality op1,op2 |
| q2 `one_completion` | 2 ops, `complete(op1)` only | PASS | FAIL false_finality op2 |
| q3 `callback_pending` | completed, callback queued, `completion_retires_callbacks=false` | PASS | FAIL false_finality op1 |
| q4 `copyback_pending` | completed, copyback deferred, `completion_retires_copybacks=false` | PASS | FAIL false_finality op1 |
| q5 `full_drain` | all completed, callback and copyback done | PASS | PASS retired |
| q6 `stop_retires_by_guarantee` | as q1, `stop_retires_queued=true` | PASS | PASS retired |
| q7 `guarantee_missing` | as q1, key undeclared | PASS | ESCALATE guarantee_unknown op1,op2 |
| q8 `barrier` | ops pending, barrier, `barrier_retires_all=true` | FAIL no_signal | PASS retired |
| q9 `silent_handoff` | ops pending, no signal | FAIL no_signal | FAIL false_finality op1,op2 |
| q10 `new_owner_ops` | op1 drained; `submit(op3)` after handoff | PASS | PASS retired |

All 10 observed verdicts equal the PACK's authored verdicts (`demo.py` section 2).

## Oracle

`oracle.py` walks the events once with a state per op part (OPEN, MAYBE, SHUT) and stops reading at the handoff. It is written apart from arm B's set replay. It agrees with arm B on all plants and on an exhaustive sweep: every valid order of 1..6 events over a fixed 15-token alphabet (6 op events for each of `op1`, `op2`, plus `stop_requested`, `barrier`, `handoff(owner2)`), with the loader's rules as the fixed invalid-sequence filter, under all 81 provider tables (each key true, false or undeclared). Printed size: 30727 event orders x 81 tables = 2488887 checks, 0 disagree.

## Gate and DENY codes

`python3 -B finality_gate.py CASES.json DECLARED.json` prints the table and compares it with the declared rows, in order. Exit 0 when equal, 1 on any difference (a row swap is two mismatched rows; equal verdict counts do not hide a mismatch), 2 on DENY with empty stdout and exactly one stderr line `DENY <code>: <detail>`.

| code | when |
|---|---|
| `bad_input` | detail starts with the variant: `unknown_event`, `complete_before_submit`, `event_before_submit`, `done_before_queued`, `duplicate_event`, `duplicate_handoff`, `missing_handoff`, `guarantee_not_bool` (anything but JSON `true`/`false`, including `"true"`, `1`, `null`), `bom`, `cr`, `oversized` (over 16384 bytes), `unknown_key`, `missing_key`, `bad_type`, `bad_name`, `unknown_provider`, `duplicate_id`, `row_shape` |
| `bad_json` | not UTF-8, not JSON, `NaN`/`Infinity`, duplicate object key |
| `bad_timeout` | `TIMEOUT` in either file is not exactly `{"seconds":300,"on_expiry":"DENY"}`; DENY is the only accepted `on_expiry` |
| `timeout` | the gate ran past `TIMEOUT.seconds`; on_expiry DENY |
| `missing_input` | wrong argument count or unreadable file |

## How to run (from this folder)

```
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B oracle.py
python3 -B mutants.py
python3 -B finality_gate.py cases.json declared.json
sha256sum -c SHA256SUMS
```

`mutants.py` runs the unmutated control first (it must survive, else exit 2), then each mutant in a fresh child `python3 -B` that prints `PROBE_LOADED <mutant>` only after confirming the mutated module is the one under test. Only a test assertion failure with the probe seen is a kill; a crash, a timeout or a missing probe line (RUNNER_ERROR) never is. Required (15): `a_checks_retirement`, `b_stop_is_final`, `b_one_completion_is_final`, `callback_ignored`, `copyback_ignored`, `unknown_guarantee_is_true`, `escalate_as_pass`, `new_owner_ops_counted`, `barrier_ignored`, `string_bool_accepted`, `expiry_not_deny`, `table_compare_counts_only`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `probe_unchecked`. Result: 15 killed, 0 survived, 0 crash, 0 timeout, 0 runner error, control survived.

## Team-use analogy (an analogy, not the tested claim)

On a shared box a folder or branch is handed to the next agent once a "done" message arrives, but the earlier owner's queued work can still land in it (a background job, a pending write, a scheduled follow-up commit). Listing that outstanding work as events before a handoff would let this gate refuse a handoff backed only by a stop request or one finished job, and escalate when nobody declared what retires a queued job. This is an analogy only; the fixtures are synthetic event traces and nothing here runs against a real job queue.

## Limits / does not claim

- Not a Quietus reproduction. Nothing from its formal model, proofs, tooling, driver study or figures is reproduced or checked; all paper figures are UNVERIFIED here.
- No DMA, driver, kernel or hardware model. The gate borrows only the shape of the property: an operation from the previous use must be retired before a new owner takes over.
- No claim about any real provider's guarantees, or that any real driver is safe or unsafe.
- The four guarantee keys are not complete; real providers may retire work in ways this table cannot express.
- `on_unmeasured`: whether real jobs follow the declared event shape.

Implementation is complete; verification is the review's step.
