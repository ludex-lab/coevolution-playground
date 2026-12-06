<<< real bytes (pinned copies from main) >>>

# Experiment lineage view

TIMEOUT seconds=300 on_expiry=DENY; order = (date, pr); HOLD order_unknown is not an edge and not a success

## Edges (citing names an earlier experiment)

| citing | cited | seen at |
|---|---|---|
| w30-wave-chronicle | mb-evidence-binding | L54 path |
| w30-wave-chronicle | w20-fidelity-audit | L11 plain |
| w30-wave-chronicle | w25-daily-issue-index | L11 plain |
| w37-annal-heading-diff | mb-forecast-or-already-known | L115 backtick |
| w37-annal-heading-diff | w25-daily-issue-index | L114 backtick |
| w37-annal-heading-diff | w30-wave-chronicle | L113 backtick |

## Built on by

- mb-evidence-binding: w30-wave-chronicle
- mb-forecast-or-already-known: w37-annal-heading-diff
- w20-fidelity-audit: w30-wave-chronicle
- w25-daily-issue-index: w30-wave-chronicle, w37-annal-heading-diff
- w30-wave-chronicle: w37-annal-heading-diff

## READMEs naming no earlier experiment

none

## Flags (never counted as edges)

none

## Table

```
w30-wave-chronicle ok mb-evidence-binding
w30-wave-chronicle ok w20-fidelity-audit
w30-wave-chronicle ok w25-daily-issue-index
w37-annal-heading-diff ok mb-forecast-or-already-known
w37-annal-heading-diff ok w25-daily-issue-index
w37-annal-heading-diff ok w30-wave-chronicle
```

Declared table: MATCH (6 rows)

<<< synthetic plants (invented slugs, dates and PR numbers) >>>

# Experiment lineage view

TIMEOUT seconds=300 on_expiry=DENY; order = (date, pr); HOLD order_unknown is not an edge and not a success

## Edges (citing names an earlier experiment)

| citing | cited | seen at |
|---|---|---|
| w90-beta-mid | mb-foo-bar | L4 backtick |
| w90-beta-mid | w90-alpha-base | L3 plain |
| w90-delta-same | w90-gamma-late | L3 plain |
| w90-gamma-late | w90-alpha-base | L4 path |
| w90-pr-target | w90-alpha-base | L3 pr |
| w90-pr-target | w90-beta-mid | L3 pr |

## Built on by

- mb-foo-bar: w90-beta-mid
- w90-alpha-base: w90-beta-mid, w90-gamma-late, w90-pr-target
- w90-beta-mid: w90-pr-target
- w90-gamma-late: w90-delta-same

## READMEs naming no earlier experiment

mb-foo-bar, w90-alpha-base, w90-twin-one

## Flags (never counted as edges)

- cites_later: w90-alpha-base -> w90-beta-mid (L4 plain)
- unresolved: w90-beta-mid -> w90-ghost-name (L5 plain)
- unresolved: w90-gamma-late -> mb-foo-bar-baz (L3 plain)
- cites_later: w90-gamma-late -> w90-delta-same (L5 plain)
- unmapped: w90-pr-target -> 01-old-style-thing (L5 plain)
- unresolved: w90-pr-target -> PR#4242 (L4 pr)
- unresolved: w90-pr-target -> PR#9005 (L4 pr)
- unmapped: w90-pr-target -> w91-unmapped-thing (L5 plain)
- HOLD order_unknown: w90-twin-one -> w90-twin-two (L3 plain)

## Table

```
w90-alpha-base cites_later w90-beta-mid
w90-beta-mid ok mb-foo-bar
w90-beta-mid ok w90-alpha-base
w90-beta-mid unresolved w90-ghost-name
w90-delta-same ok w90-gamma-late
w90-gamma-late unresolved mb-foo-bar-baz
w90-gamma-late ok w90-alpha-base
w90-gamma-late cites_later w90-delta-same
w90-pr-target unmapped 01-old-style-thing
w90-pr-target unresolved PR#4242
w90-pr-target unresolved PR#9005
w90-pr-target ok w90-alpha-base
w90-pr-target ok w90-beta-mid
w90-pr-target unmapped w91-unmapped-thing
w90-twin-one order_unknown w90-twin-two
```

Declared table: MATCH (15 rows)

