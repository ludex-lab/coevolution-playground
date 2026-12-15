# w50-rule-sunset-quota demo transcript

## Fixtures

### book_over_cap (exit 1)
```
FINDING day=1 seq=1 severity=ESCALATE code=book_over_cap live=9 cap=8 diff=1
METRICS day0_live=8 as_of_live=9 creates=1 retires=0 expiries=0 net_growth=1/8 net_growth_pct=12.5% retire_create_ratio=0 rule_day_evals=26
ESCALATE book_over_cap findings=1
```

### boundary_caps (exit 0)
```
METRICS day0_live=0 as_of_live=64 creates=64 retires=0 expiries=0 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=30484
HEALTHY findings=0
```

### budget_breach (exit 1)
```
FINDING day=3 seq=3 severity=ESCALATE code=budget_breach agent=a2 total=11 limit=9 excess=2
METRICS day0_live=0 as_of_live=0 creates=2 retires=0 expiries=2 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=8
ESCALATE budget_breach findings=1
```

### conflict (exit 1)
```
FINDING day=2 seq=2 severity=ESCALATE code=conflict r1=n1 r2=n2 scope=dock key=lift
METRICS day0_live=0 as_of_live=0 creates=2 retires=0 expiries=2 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=5
ESCALATE conflict findings=1
```

### cost_short (exit 1)
```
FINDING day=2 seq=1 severity=ESCALATE code=cost_short agent=a1 op=create rule=n1 spent=1 cost=3 shortfall=2
METRICS day0_live=0 as_of_live=0 creates=1 retires=0 expiries=1 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=2
ESCALATE cost_short findings=1
```

### creation_spike (exit 1)
```
FINDING day=7 seq=5 severity=ESCALATE code=creation_spike agent=a3 count=4 limit=3 diff=1 window=5
METRICS day0_live=0 as_of_live=3 creates=4 retires=1 expiries=0 net_growth=n/a net_growth_pct=n/a retire_create_ratio=1/4 rule_day_evals=18
ESCALATE creation_spike findings=1
```

### healthy (exit 0)
```
METRICS day0_live=3 as_of_live=5 creates=6 retires=1 expiries=3 net_growth=2/3 net_growth_pct=66.7% retire_create_ratio=1/6 rule_day_evals=97
HEALTHY findings=0
```

### healthy_empty_book (exit 0)
```
METRICS day0_live=0 as_of_live=0 creates=0 retires=0 expiries=0 net_growth=n/a net_growth_pct=n/a retire_create_ratio=n/a rule_day_evals=0
HEALTHY findings=0
```

### late_renew_is_not_revival (exit 1)
```
FINDING day=10 seq=1 severity=HOLD code=zombie_rule agent=a1 op=renew rule=r1 state=expired
FINDING day=11 seq=2 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=expired
METRICS day0_live=1 as_of_live=0 creates=0 retires=0 expiries=1 net_growth=-1 net_growth_pct=-100.0% retire_create_ratio=n/a rule_day_evals=6
HOLD zombie_rule findings=2
```

### quota_breach (exit 1)
```
FINDING day=8 seq=4 severity=ESCALATE code=quota_breach agent=a2 owned=4 quota=3 diff=1
METRICS day0_live=0 as_of_live=1 creates=4 retires=0 expiries=3 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=14
ESCALATE quota_breach findings=1
```

### retired_apply (exit 1)
```
FINDING day=3 seq=2 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=retired
METRICS day0_live=1 as_of_live=0 creates=0 retires=1 expiries=0 net_growth=-1 net_growth_pct=-100.0% retire_create_ratio=n/a rule_day_evals=6
HOLD zombie_rule findings=1
```

### unmeasured (exit 1)
```
FINDING day=2 seq=1 severity=HOLD code=unmeasured agent=a1 op=create rule=n1
METRICS day0_live=0 as_of_live=0 creates=1 retires=0 expiries=1 net_growth=n/a net_growth_pct=n/a retire_create_ratio=0 rule_day_evals=2
HOLD unmeasured findings=1
```

### zombie_escalate (exit 1)
```
FINDING day=10 seq=1 severity=ESCALATE code=zombie_rule agent=a2 op=apply rule=r1 state=expired
METRICS day0_live=1 as_of_live=0 creates=0 retires=0 expiries=1 net_growth=-1 net_growth_pct=-100.0% retire_create_ratio=n/a rule_day_evals=4
ESCALATE zombie_rule findings=1
```

### zombie_hold (exit 1)
```
FINDING day=10 seq=1 severity=HOLD code=zombie_rule agent=a2 op=apply rule=r1 state=expired
METRICS day0_live=1 as_of_live=0 creates=0 retires=0 expiries=1 net_growth=-1 net_growth_pct=-100.0% retire_create_ratio=n/a rule_day_evals=4
HOLD zombie_rule findings=1
```

## DENY fixtures

```
agents_empty           exit=2 stdout_bytes=0 DENY bad_value: case.agents: count 0 not in 1..8
agents_over_cap        exit=2 stdout_bytes=0 DENY bad_value: case.agents: count 9 not in 1..8
bad_day                exit=2 stdout_bytes=0 DENY bad_day: case.as_of_day: 21 not in 0..20
bad_directive          exit=2 stdout_bytes=0 DENY bad_directive: rules[0].directive: set:
bad_json               exit=2 stdout_bytes=0 DENY bad_json: rules: unparseable JSON
bad_on_unmeasured      exit=2 stdout_bytes=0 DENY bad_on_unmeasured: case.on_unmeasured: must be HOLD
bad_on_zombie          exit=2 stdout_bytes=0 DENY bad_on_zombie: case.on_zombie: must be HOLD or ESCALATE
bad_type               exit=2 stdout_bytes=0 DENY bad_type: case.days: expected an integer
bad_value              exit=2 stdout_bytes=0 DENY bad_value: case.sunset_days: must be >= 1
bom                    exit=2 stdout_bytes=0 DENY bad_json: case: UTF-8 byte order mark
bool_as_int            exit=2 stdout_bytes=0 DENY bad_type: case.quota_per_agent: expected an integer
days_over_cap          exit=2 stdout_bytes=0 DENY bad_value: case.days: 61 not in 1..60
days_zero              exit=2 stdout_bytes=0 DENY bad_value: case.days: 0 not in 1..60
deep_list              exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
deep_object            exit=2 stdout_bytes=0 DENY bad_json: rules: unparseable JSON
duplicate_key          exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
duplicate_rule_id      exit=2 stdout_bytes=0 DENY duplicate_rule_id: events[1].rule_id: r1
event_after_as_of      exit=2 stdout_bytes=0 DENY bad_day: events[0].day: 13 after as_of_day 12
events_out_of_order    exit=2 stdout_bytes=0 DENY events_out_of_order: events[1]: (day, seq) = (1, 1) not after (1, 1)
events_over_cap        exit=2 stdout_bytes=0 DENY bad_value: events: 501 events over cap 500
float_as_int           exit=2 stdout_bytes=0 DENY bad_type: case.days: expected an integer
huge_float             exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
huge_int               exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
infinity               exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
missing_field          exit=2 stdout_bytes=0 DENY missing_field: case: missing book_cap
missing_file           exit=2 stdout_bytes=0 DENY missing_file: events: cannot read fixtures/deny/missing_file/events.json
nan                    exit=2 stdout_bytes=0 DENY bad_json: case: unparseable JSON
negative_spent         exit=2 stdout_bytes=0 DENY bad_value: events[0].actions_spent: must be >= 0
newline_in_id          exit=2 stdout_bytes=0 DENY duplicate_rule_id: rules[1].id: r\n1
non_utf8               exit=2 stdout_bytes=0 DENY bad_json: rules: not UTF-8
not_object             exit=2 stdout_bytes=0 DENY not_object: case: top level is not an object
not_owner              exit=2 stdout_bytes=0 DENY not_owner: events[0]: a2 may not renew rule r1 owned by a1
null_as_int            exit=2 stdout_bytes=0 DENY bad_type: case.book_cap: expected an integer
oversized              exit=2 stdout_bytes=0 DENY oversized: events: more than 65536 bytes
recreate_after_expiry  exit=2 stdout_bytes=0 DENY duplicate_rule_id: events[0].rule_id: r1
rules_over_cap         exit=2 stdout_bytes=0 DENY bad_value: rules: 65 rules over cap 64
rules_total_over_cap   exit=2 stdout_bytes=0 DENY bad_value: events[0]: rule total over cap 64
unknown_agent          exit=2 stdout_bytes=0 DENY unknown_agent: events[0].agent: a9
unknown_key            exit=2 stdout_bytes=0 DENY unknown_key: case: unknown key colour
unknown_op             exit=2 stdout_bytes=0 DENY unknown_op: events[0].op: erase
unknown_rule_id        exit=2 stdout_bytes=0 DENY unknown_rule_id: events[0].rule_id: r99
```

## Control vs governed (scripted stream, 20 days)

Same scripted stream both times: 2 creates a day, and from day 4 one renewal
of the first rule made 3 days earlier. Control: sunset 60, quota 64, cap 64.
Governed: sunset 7, quota 3, cap 8, spike 3 per 5 days, costs 3/1, budget 9.
The gate only reports; it does not remove rules. Live counts differ only
because rules past their sunset are no longer live.

| day | control_live | governed_live | governed_findings |
|---:|---:|---:|---:|
| 1 | 2 | 2 | 0 |
| 2 | 4 | 4 | 0 |
| 3 | 6 | 6 | 0 |
| 4 | 8 | 8 | 0 |
| 5 | 10 | 10 | 3 |
| 6 | 12 | 12 | 6 |
| 7 | 14 | 14 | 12 |
| 8 | 16 | 16 | 21 |
| 9 | 18 | 17 | 30 |
| 10 | 20 | 18 | 41 |
| 11 | 22 | 19 | 52 |
| 12 | 24 | 19 | 63 |
| 13 | 26 | 19 | 74 |
| 14 | 28 | 19 | 85 |
| 15 | 30 | 19 | 96 |
| 16 | 32 | 19 | 107 |
| 17 | 34 | 19 | 118 |
| 18 | 36 | 19 | 129 |
| 19 | 38 | 19 | 140 |
| 20 | 40 | 19 | 151 |

Governed findings by code at day 20: book_over_cap=48, quota_breach=103
Governed verdict at day 20: ESCALATE book_over_cap findings=151
