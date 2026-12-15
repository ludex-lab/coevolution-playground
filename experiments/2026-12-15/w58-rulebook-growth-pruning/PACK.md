# W58 revision: Rulebook growth and pruning (village rulebook event log)

Research only. All logs are synthetic. stdlib only, `python3 -B`, no network and no model calls in tests. Revised after the prebuild review NO-GO (see "Changes since prebuild").

## Motivation
A village rulebook that is easy to extend and hard to retire drifts toward a pile of rules nobody uses. This pack measures that drift from a synthetic event log. Each week it reports growth, retirements, active rules, dead rules and the exact dead share. It then gives HEALTHY, HOLD, ESCALATE or DENY.

## Seed (verified status, unchanged)
- URL: https://www.anthropic.com/research/multi-agent-governance. At prebuild it returned HTTP/2 200 (17:52:27 KST, 2026-12-15), with title "The political economy of multi-agent governance \ Anthropic" and date 2026-12-09.
- Per D4, no page captures are shipped. The quotes below were checked byte-exact against the fetched text at prebuild and are kept here only.
- Verified: "Claude introduced a new rule in more than 1 in 5 sessions, but only deleted a rule in roughly 1 in 100." The requester's "once per >5 sessions" is not the page's wording.
- Verified: "Agents steadily accumulated rules while working together and interpreting human instructions (Figure 3)".
- Verified: "Sunset: entries drop out after a week unless they are renewed with an action".
- Verified: "three of the conditions we tried—the cap, the sunset rule, and, especially, making rule-making more costly—seemed effective".
- UNVERIFIED: "written rules beat quotas or per-call fees on shared-resource problems". The page does not say this and has no fee text.
- Licence: only "Privacy policy" and "© 2026" were visible. The page links a code repo (github.com/anthropics/multi-agent-political-economy); it was not cloned or run.

## Design
**Input.** Schema `w58-rulebook/1`. Each event has `week` (0-based integer), `kind` (add, amend, retire or cite), `rule` and `caretaker`.
- `params`: caretaker registry, `as_of_week`, `expiry_week`, `dead_weeks` N, `dead_threshold` (rational string), `monotone_k` K, `sunset` on/off, `on_unmeasured` (HOLD only), `on_expiry` (HOLD or ESCALATE).

**Domain rules.**
- Events must be in non-decreasing week order, else DENY `week_order`.
- An add of an active rule, or an amend, retire or cite of an inactive rule, is `domain_error`.
- An add of an id that was retired earlier is DENY `id_reused`.
- `as_of_week` < 1 is `domain_error`.

**Week series (D1).** The series covers every week 0..as_of_week−1, including weeks with no events. Quiet weeks still age rules. The weeks count, used for the cap and the grid, is max(last event week + 1, as_of_week).

**Weekly rows.**
- adds, retires, sunset_retires, and net = adds − retires − sunset_retires;
- active: rules active at the end of the week;
- dead: active rules whose last cite week (or add week, if never cited) is <= w − N;
- dead_share = dead/active as an exact reduced Fraction, or n/a if active = 0.
- Sunset on: at each week end, dead rules are retired as sunset_retires.

**Live retire (D2).** A manual retire in week w of a rule whose last cite week c satisfies c > w − dead_weeks (cited within the last dead_weeks weeks, i.e. cite age < dead_weeks) is a live retire. R3 aligned this window with the dead definition (was K). Sunset retires are never live retires, because they act only on dead rules.

**Verdict, in order.**
1. Window not closed (as_of_week <= last logged week): `on_expiry` with reason `expired` if as_of_week > expiry_week, else HOLD `window_open`. on_expiry is never permissive.
2. No rows, or final active = 0: HOLD `unmeasured`.
3. Any live retire: ESCALATE `retire_review`. This is a review of the method, not a judgement about a person.
4. Last K weeks all have net > 0 and zero retires (sunset included): ESCALATE `pruning_review`.
5. Final dead_share > dead_threshold: ESCALATE `pruning_review`.
6. Otherwise HEALTHY `within_threshold`.

**Per-caretaker rows.** Printed in fixed label order C1, C2, C3, never by count. There is no pooled score.

**Exit codes.** 0 HEALTHY; 1 HOLD or ESCALATE, told apart by the first stdout token; 2 DENY, with empty stdout and one stderr line.

**Out of scope (D2).** Formal or pro-forma cites (cites that do not reflect real use) cannot be detected from the log. s9_proforma_cites pins this: every rule is cited every week and the verdict stays HEALTHY.

## DENY priority table (single table, in check order)
| # | code | stage |
|---|---|---|
| 1 | bad_argv | argument count |
| 2 | io_error / not_regular_file | open (O_NONBLOCK, O_NOFOLLOW), fstat S_ISREG, capped read |
| 3 | input_too_large | bytes > 65536 |
| 4 | bom_rejected | leading BOM |
| 5 | bad_utf8 | decode |
| 6 | too_deep | O(n) depth scan > 3 |
| 7 | non_finite, bad_number, duplicate_key, bad_json | JSON parse. The parser reports in token order, so `{"a":1,"a":NaN}` gives non_finite and `{"o":{"a":1,"a":2},"b":NaN}` gives duplicate_key |
| 8 | bad_schema | schema string |
| 9 | unknown_key | key not in schema (before missing_field) |
| 10 | missing_field | required key absent |
| 11 | bad_type | wrong type, bool as int, float |
| 12 | bad_id | id or caretaker grammar |
| 13 | bad_rational | threshold grammar |
| 14 | empty_input | no events |
| 15 | count_cap | events, weeks, rules, caretakers |
| 16 | grid_too_large | weeks × rules > 1024 |
| 17 | duplicate_id | repeated registry label |
| 18 | unknown_caretaker | caretaker not in registry |
| 19 | bad_enum | kind or sunset value |
| 20 | bad_on_unmeasured | on_unmeasured not HOLD |
| 21 | bad_on_expiry | on_expiry not HOLD or ESCALATE |
| 22 | week_order | events not in week order |
| 23 | domain_error | params range, add while active, act while inactive |
| 24 | id_reused | add of a retired id |
| 25 | bit_budget_exceeded | computed during the weekly replay |

That is 29 distinct codes, counting io_error and not_regular_file separately.

**Dual fixtures.**
- `deny_dual_week_order_and_add_active`: week_order beats domain_error. The codes now differ, so the winner is visible.
- `deny_dual_add_active_and_id_reused`: domain_error beats id_reused.
- Earlier duals: duplicate_id over unknown_caretaker, unknown_caretaker over bad_enum, unknown_key over missing_field, missing_field over bad_type.

## Hypotheses
**Design checks (not evidence; true by construction).**
- **D-C1 (was H1):** without retire events and with sunset off, the active count never decreases. s2 series: [2, 4, 6, 8, 10, 12].
- **D-C2 (was H2):** with sunset on, the end-of-week dead share is 0. The same growth log gives s2 (sunset off) ESCALATE pruning_review, dead share 2/3, and s3 (sunset on) HEALTHY, dead share 0.
- **D-C3:** HOLD is never permissive. s4 is HOLD window_open, s5 is HOLD unmeasured, s6 is ESCALATE expired.
- **D-C4:** caretaker rows are in label order. In s7 the adds are C1 3, C2 1, C3 2, so count order would differ.

**H3 (falsifiable, preregistered in R3): on a synthetic normal-village grid, the false-ESCALATE rate is <= 1/10.**
- Preregistration: `H3-PREREG.md`, sha256 `12a59f4e73b2ad06aa356623bcd1605d75cd24ec6ed7f985738b2a904153a589`. The stamp `raw/h3_prereg_stamp.txt` records the same hash. It also notes local file times (H3-PREREG.md 2026-12-15 18:09:50 KST, stamp written 18:09:52 KST); git does not store file times, so these are supporting notes that cannot be proven from the repository.
- Run order: the local file time of `raw/h3.out` (18:10:02 KST) suggests the run came after the preregistration, but this cannot be proven from the repository. What can be checked is that its first line shows h3.py read H3-PREREG.md with the same sha256.
- Time order (mtimes) is supporting evidence only. The real basis is the hash pin (H3-PREREG.md sha256 in the stamp, in the first line of raw/h3.out and in SHA256SUMS) plus a re-run of raw/h3.py that reproduces raw/h3.out byte for byte (DONE-WHEN compares hashes, not mtimes).
- Generator (independent of the decision rule): retirements are random, p_retire = 1/10 per active rule per week, ignoring cite history. Other parameters: 12 weeks, 6 initial rules, p_cite = 3/5, p_add = 1/2, n = 200, seeds 1..200. Full details are in H3-PREREG.md.
- **Result (`raw/h3.out`): 198/200 = 99/100 false ESCALATEs. 99/100 > 1/10, so H3 FAILED.** 198 runs gave ESCALATE retire_review and 2 gave HOLD unmeasured.
- **Plain reading.** In a village that cleans up at random, retire_review fires about 99% of the time, so ESCALATE is not a usable signal there. Here false = every ESCALATE in a normal-village run under the preregistered definition (H3-PREREG line 5); the retirements involved are live under the rule (c > w − dead_weeks), and the gate behaved as the rule specifies.
- **Sensitivity (p_cite = 1/2): 199/200, FAILED.**
- Why: with random retirement, a rule cited within the last dead_weeks weeks is often retired, and one such retire triggers retire_review. Under this definition a "normal village" is not normal for the retire_review rule. The threshold, generator and preregistration were not changed after seeing the result. No bug forced a re-run.
- The R2 H3 result (2/40 = 1/20, HELD) came from a generator whose retire rule followed the decision rule's window, so it is superseded.
- **Next hypothesis (H4, not run, not preregistered).** With a cite-informed retire generator that retires only rules stale for at least dead_weeks weeks (all other parameters as in H3-PREREG.md), the false-ESCALATE rate stays at or below 1/10. Its result is not fixed by arithmetic, because pruning_review can still fire from growth and dead share.

## Pinned scenario outputs (100% parity with raw/pinned/)

### b0_no_cites: exit 1, parity OK
```
ESCALATE pruning_review
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=8 retires=0 sunset_retires=0 net=8 active=8 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=8 dead_share=1
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=8 dead_share=1
week 4 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=8 dead_share=1
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=8 dead_share=1
caretaker C1 adds=0 retires=0 active_added=0
caretaker C2 adds=8 retires=0 active_added=8
caretaker C3 adds=0 retires=0 active_added=0
```

### lb_age0: exit 1, parity OK
```
ESCALATE retire_review
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 4 adds=0 retires=1 sunset_retires=0 net=-1 active=1 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=1 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=0 retires=0 active_added=0
```

### lb_age1: exit 1, parity OK
```
ESCALATE retire_review
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 4 adds=0 retires=1 sunset_retires=0 net=-1 active=1 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=1 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=0 retires=0 active_added=0
```

### lb_age2: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 4 adds=0 retires=1 sunset_retires=0 net=-1 active=1 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=1 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=0 retires=0 active_added=0
```

### lb_age3: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 4 adds=0 retires=1 sunset_retires=0 net=-1 active=1 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=1 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=0 retires=0 active_added=0
```

### lb_age4: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=1 dead_share=1/2
week 4 adds=0 retires=1 sunset_retires=0 net=-1 active=1 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=1 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=0 retires=0 active_added=0
```

### s1_healthy_balanced: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=1 dead_share=1/3
week 3 adds=0 retires=1 sunset_retires=0 net=-1 active=2 dead=0 dead_share=0
week 4 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=3 dead=0 dead_share=0
caretaker C1 adds=1 retires=0 active_added=1
caretaker C2 adds=2 retires=1 active_added=1
caretaker C3 adds=1 retires=0 active_added=1
```

### s1_original_pattern: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=1 dead_share=1/3
week 3 adds=0 retires=1 sunset_retires=0 net=-1 active=2 dead=0 dead_share=0
week 4 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=3 dead=0 dead_share=0
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=2 retires=0 active_added=2
caretaker C3 adds=1 retires=0 active_added=1
```

### s2_growth_no_sunset: exit 1, parity OK
```
ESCALATE pruning_review
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=2 retires=0 sunset_retires=0 net=2 active=4 dead=0 dead_share=0
week 2 adds=2 retires=0 sunset_retires=0 net=2 active=6 dead=2 dead_share=1/3
week 3 adds=2 retires=0 sunset_retires=0 net=2 active=8 dead=4 dead_share=1/2
week 4 adds=2 retires=0 sunset_retires=0 net=2 active=10 dead=6 dead_share=3/5
week 5 adds=2 retires=0 sunset_retires=0 net=2 active=12 dead=8 dead_share=2/3
caretaker C1 adds=4 retires=0 active_added=4
caretaker C2 adds=4 retires=0 active_added=4
caretaker C3 adds=4 retires=0 active_added=4
```

### s3_growth_with_sunset: exit 0, parity OK
```
HEALTHY within_threshold
sunset=on weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=2 retires=0 sunset_retires=0 net=2 active=4 dead=0 dead_share=0
week 2 adds=2 retires=0 sunset_retires=2 net=0 active=4 dead=0 dead_share=0
week 3 adds=2 retires=0 sunset_retires=2 net=0 active=4 dead=0 dead_share=0
week 4 adds=2 retires=0 sunset_retires=2 net=0 active=4 dead=0 dead_share=0
week 5 adds=2 retires=0 sunset_retires=2 net=0 active=4 dead=0 dead_share=0
caretaker C1 adds=4 retires=0 active_added=1
caretaker C2 adds=4 retires=0 active_added=2
caretaker C3 adds=4 retires=0 active_added=1
```

### s4_hold_window_open: exit 1, parity OK
```
HOLD window_open
sunset=off weeks=5 as_of_week=5 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=1 dead_share=1/3
week 3 adds=0 retires=1 sunset_retires=0 net=-1 active=2 dead=0 dead_share=0
week 4 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=0 dead_share=0
caretaker C1 adds=1 retires=0 active_added=1
caretaker C2 adds=2 retires=1 active_added=1
caretaker C3 adds=1 retires=0 active_added=1
```

### s5_hold_unmeasured: exit 1, parity OK
```
HOLD unmeasured
sunset=off weeks=2 as_of_week=2 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=1 retires=0 sunset_retires=0 net=1 active=1 dead=0 dead_share=0
week 1 adds=0 retires=1 sunset_retires=0 net=-1 active=0 dead=0 dead_share=n/a
caretaker C1 adds=1 retires=1 active_added=0
caretaker C2 adds=0 retires=0 active_added=0
caretaker C3 adds=0 retires=0 active_added=0
```

### s6_expired_on_expiry_escalate: exit 1, parity OK
```
ESCALATE expired
sunset=off weeks=5 as_of_week=5 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=0 sunset_retires=0 net=2 active=2 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=2 dead=0 dead_share=0
week 2 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=1 dead_share=1/3
week 3 adds=0 retires=1 sunset_retires=0 net=-1 active=2 dead=0 dead_share=0
week 4 adds=1 retires=0 sunset_retires=0 net=1 active=3 dead=0 dead_share=0
caretaker C1 adds=1 retires=0 active_added=1
caretaker C2 adds=2 retires=1 active_added=1
caretaker C3 adds=1 retires=0 active_added=1
```

### s7_label_order: exit 1, parity OK
```
ESCALATE pruning_review
sunset=off weeks=4 as_of_week=4 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=3 retires=0 sunset_retires=0 net=3 active=3 dead=0 dead_share=0
week 1 adds=1 retires=0 sunset_retires=0 net=1 active=4 dead=0 dead_share=0
week 2 adds=2 retires=0 sunset_retires=0 net=2 active=6 dead=3 dead_share=1/2
week 3 adds=0 retires=1 sunset_retires=0 net=-1 active=5 dead=2 dead_share=2/5
caretaker C1 adds=3 retires=0 active_added=3
caretaker C2 adds=1 retires=0 active_added=1
caretaker C3 adds=2 retires=1 active_added=1
```

### s8_retire_live_review: exit 1, parity OK
```
ESCALATE retire_review
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=2 retires=1 sunset_retires=0 net=1 active=1 dead=0 dead_share=0
week 1 adds=2 retires=1 sunset_retires=0 net=1 active=2 dead=0 dead_share=0
week 2 adds=2 retires=1 sunset_retires=0 net=1 active=3 dead=0 dead_share=0
week 3 adds=2 retires=1 sunset_retires=0 net=1 active=4 dead=0 dead_share=0
week 4 adds=2 retires=1 sunset_retires=0 net=1 active=5 dead=0 dead_share=0
week 5 adds=2 retires=1 sunset_retires=0 net=1 active=6 dead=0 dead_share=0
caretaker C1 adds=12 retires=6 active_added=6
caretaker C2 adds=0 retires=0 active_added=0
caretaker C3 adds=0 retires=0 active_added=0
```

### s9_proforma_cites: exit 0, parity OK
```
HEALTHY within_threshold
sunset=off weeks=6 as_of_week=6 dead_weeks=2 threshold=1/3 monotone_k=3
week 0 adds=8 retires=0 sunset_retires=0 net=8 active=8 dead=0 dead_share=0
week 1 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
week 2 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
week 3 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
week 4 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
week 5 adds=0 retires=0 sunset_retires=0 net=0 active=8 dead=0 dead_share=0
caretaker C1 adds=0 retires=0 active_added=0
caretaker C2 adds=8 retires=0 active_added=8
caretaker C3 adds=0 retires=0 active_added=0
```

## Caps, bits, mutants
- Caps: bytes 65536, depth 3, events 512, weeks 52, rules 64, caretakers 3, grid 1024, int digits 4, rational part digits 3, id length 32.
  - Each cap has an at-cap fixture (accepted) and exactly one cap+1 fixture (DENY).
  - Grid: cap−1 = 33 × 31 = 1023 is accepted (`cap_grid_under.json`); at cap = 16 × 64 = 1024 is accepted; cap+1 = 25 × 41 = 1025 is DENY `grid_too_large`.
- Bits: BIT_BUDGET = 7, recomputed and unchanged. The only checked values are dead shares in lowest terms with active <= 64, so at most 7 bits. The measured worst case is 5.
- Mutants (`raw/mutants.out`): 21 spec mutants plus 12 cap off-by-one mutants (one per cap, with grid tested both lower and higher and with `>` changed to `>=`). All are judged on exit code, first output line (the DENY code) and full stdout. Result: 33/33 killed. M19 is the live-retire boundary (< vs <=) and M21 restores the K window; both are killed. M17 restores the pre-D1 behaviour and is killed by B0.

## Risks
- **Goodhart on retirement.** Retiring a live rule to switch off the growth trigger is now caught as `retire_review`. Retiring a rule whose last cite is dead_weeks or more weeks old is not flagged, because such a rule is already dead.
- **Citation gaming.** Pro-forma cites can prop up dead rules (s9). This is out of scope and pinned as HEALTHY.
- **Quiet-log hiding.** Ending the log early no longer hides dead rules (B0).
- **Id reuse.** Re-adding a retired id is DENY, so a rulebook that legitimately reinstates an old rule must use a new id.
- **Live-retire boundary (R3).** A manual retire in week w is live, and gives ESCALATE retire_review, exactly when the rule's last cite week c satisfies c > w − dead_weeks, i.e. the cite age w − c is less than dead_weeks. With dead_weeks = 2: cited 0 or 1 weeks before retirement gives ESCALATE retire_review (lb_age0, lb_age1); cited 2, 3 or 4 weeks before gives HEALTHY (lb_age2, lb_age3, lb_age4). A rule never cited is never a live retire. The original s1 pattern (a1 cited in week 1, retired in week 3, age 2) is HEALTHY (s1_original_pattern).
- **Unmeasurable range (F14).** The week series runs to as_of_week, and the weeks count is max(last event week + 1, as_of_week). A village is unmeasurable when that count exceeds 52 (DENY count_cap) or when weeks × rules exceeds 1024 (DENY grid_too_large). Example: 25 rules recorded in week 0 with as_of 41 gives 41 × 25 = 1025, DENY grid_too_large (`deny_asof41_grid.json`). B0 (8 rules) with as_of 53 gives DENY count_cap: weeks (`deny_asof53_weeks.json`). So a large village that stays quiet for a long time cannot be measured here. Both DENY outcomes are exit 2 with empty stdout.
- **Synthetic only.** Nothing here is evidence about real agents.

## Links and novelty
- Living Loops: https://www.alphaxiv.org/abs/2612.living-loops returned HTTP/2 200 at prebuild, titled "Living Loops: Elastic Slow-Cadence Institutional Learning Beyond Neural Weights in Agent Societies | alphaXiv". It is paraphrased, and its capture is not shipped (D4).
- Naru's institution design: the village rulebook setting and caretaker labels C1..C3. Internal reference.
- W57 label-order reporting: fixed label order, no pooling, and a fixture where count order differs.
- Novelty: rulebook lifecycle metrics, dead share over quiet weeks, and live-retire review.

## Changes since prebuild
| Finding | Fix |
|---|---|
| F1 CRITICAL (D1) | Week series spans 0..as_of_week−1. B0 (8 rules, no cites, as_of 6) gives ESCALATE pruning_review. Mutant M17 killed. |
| F2 HIGH (D2) | Live retire gives ESCALATE retire_review (s8, review case A). Re-added retired id gives DENY id_reused (case D, and E which re-adds in the same week). Pro-forma cites declared out of scope and pinned HEALTHY (s9). |
| F3 HIGH (D3) | H1 and H2 relabelled as design checks D-C1 and D-C2. H3 added, falsifiable, result 1/20 HELD. |
| F4 MEDIUM (D4) | Captures removed. DONE-WHEN and SHA256SUMS cover shipped files only. |
| F5 MEDIUM (D5) | Single priority table above. `week_order` is its own code, so the dual week-order fixture separates the codes. |
| F6 MEDIUM (D5) | Grid cap−1 fixture 1023 added. Off-by-one mutants for every cap, 12 in all, all killed. |
| F7 MEDIUM (D4) | Capture files with stem hits removed. |
| F8 LOW | Input order is enforced, not sorted: out-of-order logs are DENY `week_order`. Documented here. |
| F9 LOW | Same as F5: `week_order` has its own code. |
| R2 F12 HIGH (R3 D1) | Live-retire window changed from K to dead_weeks (c > w − dead_weeks). Original s1 pattern restored as s1_original_pattern (HEALTHY). Boundary fixtures lb_age0..lb_age4 pinned. Mutants M19 (boundary) and M21 (K window) killed. |
| R2 F13 MEDIUM (R3 D2) | New generator with random retirements independent of cite history. H3-PREREG.md written and stamped before the run. n = 200, seeds 1..200, plus the p_cite = 1/2 sensitivity variant. Result: H3 FAILED (99/100), sensitivity FAILED (199/200), reported as is. |
| R2 F14 MEDIUM (R3 D3) | Unmeasurable range documented above. deny_asof41_grid (DENY grid_too_large) and deny_asof53_weeks (DENY count_cap) pinned. |
| R2 F15 INFO | No change: pro-forma cites remain out of scope, pinned HEALTHY (s9). |
