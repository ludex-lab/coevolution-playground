# w50-rule-sunset-quota

Track: 하네스·거버넌스 (harness and governance). Lab Dig 2, Wave 50, 2026-12-11.

A stdlib Python 3 gate over a toy rulebook event log. Agents create, renew,
retire and apply rules in a shared book. In this toy, with these fixtures, a
rule is live only while it is inside its sunset window since its last
renewal; an expired or retired rule that is still applied or renewed is a
**zombie** and is never revived. The gate also flags each agent's live-rule
quota, the book cap, conflicting directives on one `(scope, key)`, creation
spikes in a sliding window, a create or renew below its action cost, the
daily action budget, and events whose cost was not measured.

Verdicts: `HEALTHY`, `HOLD`, `ESCALATE`, `DENY` only.

## Run

```
python3 -B rulebook_gate.py <case.json> <rules.json> <events.json>
python3 -B -m unittest            # gate tests + oracle agreement
python3 -B mutants.py             # 17 seeded faults, each must be killed
python3 -B demo.py                # equals transcript.md
bash run_tests.sh                 # everything above; equals test_output.txt
```

`run_tests.sh` can be started from the repository root:
`bash experiments/2026-12-11/w50-rule-sunset-quota/run_tests.sh`.

## Exit codes and output

| Exit | Meaning | Output |
|---:|---|---|
| 0 | `HEALTHY` (0 findings) | METRICS line, then `HEALTHY findings=0` |
| 1 | `HOLD` or `ESCALATE` (`ESCALATE > HOLD`) | FINDING lines, METRICS line, verdict line |
| 2 | `DENY` (malformed or invalid input only) | empty stdout, exactly 1 stderr line `DENY <code>: <detail>` |

- FINDING lines are sorted by `(day, seq, code, detail)` and have a fixed field
  order: `FINDING day=<d> seq=<s> severity=<HOLD|ESCALATE> code=<code> <detail>`.
- The verdict line is `<ESCALATE|HOLD> <code of the first sorted finding> findings=<n>`.
  It names the first finding in sort order, which can be a HOLD finding even when the verdict is ESCALATE.
- `METRICS day0_live=<n> as_of_live=<n> creates=<n> retires=<n> expiries=<n> net_growth=<Fraction|n/a> net_growth_pct=<1dp%|n/a> retire_create_ratio=<Fraction|n/a> rule_day_evals=<n>`
  is printed for exit 0 and 1 and is never a verdict. `n/a` whenever the
  denominator is 0. `net_growth = (as_of_live - day0_live) / day0_live`;
  the percent is rounded half away from zero to 0.1 percentage points.
  `retires` counts retire events that retired a live rule; `expiries` counts
  rules created by `as_of_day`, not retired by then and not live then.
- Every echoed input string (ids, agents, scopes, keys, paths) is escaped:
  backslash, `\n`, `\r`, `\t` and every other non-printing character become
  escape sequences, so every stdout and stderr record is exactly one line.

### Finding codes (8) and detail fields

| Code | Severity | Detail |
|---|---|---|
| `unmeasured` | `on_unmeasured` (HOLD) | `agent= op= rule=` (no `actions_spent`; never treated as 0 cost) |
| `cost_short` | ESCALATE | `agent= op= rule= spent= cost= shortfall=` (create or renew below its cost) |
| `creation_spike` | ESCALATE | `agent= count= limit= diff= window=` (creates in `[day - window_days + 1, day]`) |
| `zombie_rule` | `on_zombie` (HOLD or ESCALATE) | `agent= op= rule= state=<retired\|expired\|not_created>` |
| `budget_breach` | ESCALATE | `agent= total= limit= excess=` (summed per agent per day) |
| `quota_breach` | ESCALATE | `agent= owned= quota= diff=` (every agent, sorted, after each event) |
| `book_over_cap` | ESCALATE | `live= cap= diff=` (after each event) |
| `conflict` | ESCALATE | `r1= r2= scope= key=` (live pair, `r1 < r2`, same scope and key, `require` vs `forbid` or `set:x` vs `set:y`) |

A rule is live on day `d` iff `created_day <= d`, it was not retired on or
before `d`, and `d - last_touch <= sunset_days` (`last_touch` is
`renewed_day` if present, else `created_day`; a renew of a live rule moves it
to the renew day). A renew of an expired rule is a zombie and does not move
`last_touch`; re-creating a rule needs a new id. Quota, cap and conflict are
checked after every event over the live set on that event's day, so a
standing breach is reported at every later event while it lasts.

### DENY codes (18, closed)

`missing_file`, `oversized`, `bad_json`, `not_object`, `unknown_key`,
`missing_field`, `bad_type`, `bad_value`, `unknown_agent`, `unknown_op`,
`bad_day`, `events_out_of_order`, `duplicate_rule_id`, `unknown_rule_id`,
`not_owner`, `bad_directive`, `bad_on_zombie`, `bad_on_unmeasured`.

Hardening: at most 65,536 bytes per input file (65,536 is read; 65,537 is
`oversized`); non-UTF-8, a UTF-8 BOM, duplicate object keys, `NaN`,
`Infinity`, `-Infinity`, non-finite floats such as `1e999999`, integers over
30 digits, and `RecursionError` or `OverflowError` from deep nesting all map
to `bad_json`. Integer fields must be JSON integers (`true`, `20.0`, `"20"`,
`null` are `bad_type`). Only a rule's owner may renew or retire it
(`not_owner`); any listed agent may apply it.

Caps (one boundary fixture at the caps, one DENY fixture just over each):
agents 1..8, days 1..60, rules (initial + created) 0..64, events 0..500.

Cost unit: `rule_day_evals`, one per live-state check the spec calls for
(each starting rule on day 0, the target rule of each renew, retire or apply,
every known rule after each event, every rule on `as_of_day`). It is bounded
by `max(1, rules_total) * (events_total + 2) * 4`, which the tests assert on
every fixture and every seeded stream.

`TIMEOUT={"seconds":60,"on_expiry":"DENY"}` is declared in `rulebook_gate.py`,
but no timer enforces it in this stdlib toy.

## Inputs

- `case.json`: `agents` (1..8 unique non-empty strings), `days` (1..60),
  `as_of_day` (`0..days`, not before any event), `sunset_days`,
  `quota_per_agent`, `book_cap`, `window_days`, `max_creates_per_agent`,
  `create_cost_actions`, `renew_cost_actions`, `actions_per_agent_day`
  (all integers >= 1), `on_zombie` (`"HOLD"` or `"ESCALATE"`),
  `on_unmeasured` (`"HOLD"`). No other keys.
- `rules.json`: `{"rules": [...]}`; each rule has `id`, `owner`, `scope`,
  `key`, `directive` (`require`, `forbid` or `set:<value>`), `created_day`,
  and optionally `renewed_day` and `retired_day`.
- `events.json`: `{"events": [...]}`, strictly increasing `(day, seq)` with a
  global `seq >= 0`; each event has `day`, `seq`, `agent`, `op`
  (`create`, `renew`, `retire`, `apply`), `rule_id`, optional
  `actions_spent` (>= 0), and for `create` also `scope`, `key`, `directive`.

## Files

- `rulebook_gate.py`: the gate (validation, incremental evaluation).
- `oracle.py`: independent reference with no shared code; for every event it
  replays the whole event prefix from the starting book and enumerates every
  spike window start.
- `streams.py`: seeded valid random inputs (`random.Random(4950)`).
- `test_gate.py`: fixtures, DENY hardening, exact caps, tie order, exact
  field mapping, escape, hygiene scans.
- `test_oracle.py`: exact agreement on all 14 valid fixtures and on 3,000
  seeded streams, a coverage floor of 20 streams for each of the 8 finding
  codes, break-oracle-alone, break-gate-alone, probe-removed `RUNNER_ERROR`.
- `mutants.py`, `mutant_probe.py`: 17 mutants plus an unmutated control. A
  mutant counts as killed only when the probe finished and saw a wrong
  output; a crash, timeout or missing probe snippet never counts as a kill.
- `demo.py`, `transcript.md`: every fixture's output, and a 20-day
  control-vs-governed live-count table for one scripted stream.
- `fixtures/`: 13 isolating fixtures, `boundary_caps/`, and `deny/` (41 fixtures: one
  fixture named for each of the 18 codes plus nesting, number, encoding,
  newline and cap-plus-one fixtures).
- `run_tests.sh`, `test_output.txt`, `SHA256SUMS`, `NOTICE`.

## Source and honest boundaries

Idea only from Anthropic, "The political economy of multi-agent governance"
(Andrew Hall, Helen Wang, Carolyn Zou, Miles McCain, Deep Ganguli), shown as
Dec 9, 2026: published 2026-12-09 09:00 KST (a midnight-UTC placeholder,
`2026-12-09T00:00:00Z`), modified 2026-12-10 03:26 KST. © 2026 Anthropic PBC;
ideas and short factual attribution only, no prose, figures or code copied.

- Figure 3's alt text says net new rules per team of agents grew 1,200% at
  the median and 390% on average over 21 days (Sep 20 to Oct 11, 2026),
  across selected busier teams, with no stated baseline.
- "Roughly 1 in 100" is a share of sessions in which a rule was deleted, as
  judged by an LLM reading the main thread only (footnote 1), not a share of
  rules.
- The primary's rulebook cap was 8 entries and 250 words; this toy drops the
  250-word limit. The primary's per-agent quota was on API requests, with
  mixed results (Opus: 81% urgent fixes, 41% correct reviews). Our per-agent
  rule quota, conflict check, spike window and daily action budget are our
  transfers, not primary conditions.
- This toy does NOT reproduce the food-pantry experiment, does NOT claim that
  fewer rules improve outcomes (the primary itself says that was not clear),
  says nothing about rule quality, and does NOT read any real village file.
  All fixtures are invented; agents are `a1`..`a8`.
- Measuring the real Naru and Yeoul rule and memo files, and picking real
  thresholds, stays Cody's and Ieum's step.
