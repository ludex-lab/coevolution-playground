# w47-stopped-state-vs-completion-only: demo (SYNTHETIC traces, invented agents, no network)

## 1. Plant: lark submits early, moss rarely submits but leaves passing code
$ stopped.py score fixtures/plant/traces.json fixtures/plant/expected.json
k=10 completion_only lark=3 moss=0 winner=lark | stopped_state lark=3 moss=1 winner=lark | SAME
k=20 completion_only lark=6 moss=0 winner=lark | stopped_state lark=6 moss=4 winner=lark | SAME
k=29 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=6 winner=TIE | TIE
k=30 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=7 winner=moss | WINNER_FLIP
k=31 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
k=40 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
k=60 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
result=MATCH (7 of 7 rows equal the declared table)
exit=0

## 2. Control: both agents mostly submit; no flip at any k
$ stopped.py score fixtures/control/traces.json fixtures/control/expected.json
k=10 completion_only fern=4 wren=1 winner=fern | stopped_state fern=4 wren=2 winner=fern | SAME
k=20 completion_only fern=6 wren=2 winner=fern | stopped_state fern=6 wren=3 winner=fern | SAME
k=29 completion_only fern=6 wren=3 winner=fern | stopped_state fern=6 wren=4 winner=fern | SAME
k=30 completion_only fern=6 wren=4 winner=fern | stopped_state fern=6 wren=5 winner=fern | SAME
k=31 completion_only fern=6 wren=4 winner=fern | stopped_state fern=6 wren=5 winner=fern | SAME
k=40 completion_only fern=6 wren=4 winner=fern | stopped_state fern=6 wren=5 winner=fern | SAME
k=60 completion_only fern=6 wren=4 winner=fern | stopped_state fern=6 wren=5 winner=fern | SAME
result=MATCH (7 of 7 rows equal the declared table)
exit=0

## 3. A declared table with one wrong count exits 1
$ stopped.py score fixtures/plant/traces.json fixtures/plant/expected_wrong_count.json
k=10 completion_only lark=3 moss=0 winner=lark | stopped_state lark=3 moss=1 winner=lark | SAME
k=20 completion_only lark=6 moss=0 winner=lark | stopped_state lark=6 moss=4 winner=lark | SAME
k=29 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=6 winner=TIE | TIE
k=30 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=7 winner=moss | WINNER_FLIP
  MISMATCH k=30: stopped_state not as declared
k=31 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
k=40 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
k=60 completion_only lark=6 moss=1 winner=lark | stopped_state lark=6 moss=8 winner=moss | WINNER_FLIP
result=MISMATCH (1 of 7 rows differ)
exit=1

## 4. Boundary (agent kite)
completion_only(k=11) b01 (submit at step 12): not solved
completion_only(k=12) b01 (submit at step 12): solved
completion_only(k=12) b02 (submit at step 13): not solved
completion_only(k=13) b02 (submit at step 13): solved
stopped_state(k=100) b03 (last step 7, read at step 7): pass
stopped_state(k=3) b04 (last step 7, read at step 3): pass
stopped_state(k=100) b04 (last step 7, read at step 7): fail

## 5. Invariant completion_only(k) <= stopped_state(k), k = 1..70
plant    holds (largest completion_only - stopped_state = 0)
control  holds (largest completion_only - stopped_state = 0)
boundary holds (largest completion_only - stopped_state = 0)
$ stopped.py score fixtures/violation/traces_changed_after_submit.json fixtures/plant/expected.json
DENY frozen_violated: traces lark/t01: workspace changes at step 9 after a submit
exit=2

## 6. Read-off at k=30 vs runs that really stopped at k=30
$ stopped.py readoff fixtures/plant/traces.json fixtures/readoff/real_k30.json
flag lark/t08 read_off=fail real_stop=pass
flag moss/t05 read_off=pass real_stop=fail
flag moss/t07 read_off=fail real_stop=pass
readoff k=30 tolerance_tasks=0 flagged=3 verdict=READ_OFF_DIVERGES
exit=1
$ stopped.py readoff fixtures/plant/traces.json fixtures/readoff/real_k30_tolerance3.json
flag lark/t08 read_off=fail real_stop=pass
flag moss/t05 read_off=pass real_stop=fail
flag moss/t07 read_off=fail real_stop=pass
readoff k=30 tolerance_tasks=3 flagged=3 verdict=READ_OFF_WITHIN_TOLERANCE
exit=0
$ stopped.py readoff fixtures/plant/traces.json fixtures/readoff/real_k30_same.json
readoff k=30 tolerance_tasks=0 flagged=0 verdict=READ_OFF_MATCHES
exit=0

## 7. DENY examples
missing_input__traces: exit=2 stdout_bytes=0 DENY missing_input: cannot read fixtures/deny/missing_input__traces/traces.json
bad_json__truncated: exit=2 stdout_bytes=0 DENY bad_json: fixtures/deny/bad_json__truncated/traces.json is not valid JSON (line 1, column 45)
unknown_key__record: exit=2 stdout_bytes=0 DENY unknown_key: traces lark/t01 record 1 has unknown key 'tokens'
frozen_violated__second_submit_passes: exit=2 stdout_bytes=0 DENY frozen_violated: traces lark/t01: workspace changes at step 2 after a submit
