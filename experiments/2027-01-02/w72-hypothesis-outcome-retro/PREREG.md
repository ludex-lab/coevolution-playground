# PREREG: w72-hypothesis-outcome-retro (Lab Dig 2, Wave 72, 2027-01-02)

This is a small retro utility. Its output is a retro list of stated hypothesis
outcomes per day README row. It is not a confirmed finding and makes no claim
about how often hypotheses hold in general.

## Inputs
- Day READMEs on main, read by relative repo path experiments/YYYY-MM-DD/README.md
  from the repo root (found from the script location, three folders up). Range
  2026-12-15 .. 2027-01-01, with the end closed at 2027-01-01, so a day README
  dated 2027-01-02 or later is never read. No snapshot copies are shipped.
  The pinned commit is d14c9e353275bf17a1455c172ca2d0ac9666a5ca. The results
  record the git blob SHA of each day README read.
- Only 3-column table rows are read. List-format rows of earlier days are ignored.
- data/r-labels.txt: hand labels written by R (R's gold-labels.txt), verbatim.
  sha256 83f5890843e899d51d097f68a8d05e3655639380c1d9e8aa06e3f1bdd673a24d.
- data/reviewer-labels.txt: the independent reviewer's blind labels, as a line
  excerpt of the reviewer's primary label file.
  - reviewer primary label file sha256:
    112111f8617b21dc901f304f9f79c1ee3515065bad5123676aa099b8c7d1fa9e
  - excerpt (data/reviewer-labels.txt) sha256:
    2eb5683b9d728c57bb5ab079bd9fd28e281f6709011ded12f22f5c71ef4280fd
  - excerpt = original minus its first line (a one-line provenance header),
    dropped only for the word scan; the label content is unchanged.
  - Format: date | slug | outcomes | caveats. The caveat cell of two 2026-12-17
    rows contains " | ", so the parser splits each line at most three times.
    Outcomes are parsed in code as (label, verdict) pairs; version prefixes and
    tags in parentheses are not scored.

## Readers
retro reader, applied to the result cell:
- Backticks are ignored.
- Probability phrases P(H1 HELD ...) are masked before reading.
- A range such as H1-H4 HELD or H0-H3 FAILED expands to each label in the range
  (same letter, ascending numbers, span under 20).
- Otherwise a label H<n>[letter] or M<n> takes the first HELD or FAILED within
  the next 60 characters, if no other H/M label and none of ; : | . lies between.
- A verdict written before its label (HELD for H2, FAILED on H3) within 40
  characters is also read.
- S-labels (sanity checks) are not counted. M-labels are counted.
- Outcomes are listed in text order.

naive baseline: every H-label followed, within 60 characters and before the next
H-label or ; : |, by HELD or FAILED. No ranges, no M-labels, no masking.

Caveat flags per row (construction, sanity, reported_only) are word matches over
the whole row. They are reported only and never scored.

## Scoring
A row matches a label set when the multiset of (label, verdict) pairs read from
its result cell equals the hand label. Both label sets are used as gold.
- dev days: 2026-12-15 .. 2026-12-23
- held-out days: 2026-12-24 .. 2027-01-01

The reviewer saw the two 2026-12-31 rows (a sample excerpt in the pack) and the
rule text before labelling, so 25 rows are blind and 2 are not.

Reported: agreement between R labels and reviewer labels, for all 27 rows and
for the 25 blind rows; retro and naive mismatches against each label set, per
split (dev, held-out, all) and per day, for all 27 rows and for the 25 blind
rows; the retention rule result against each label set.

## Retention rule (frozen in commit 1)
The retro list is retained as a tool only if, on the held-out days,
retro mismatches = 0 AND retro mismatches are strictly fewer than naive
mismatches. The rule is evaluated on the 27-row sets: against R labels and
against reviewer labels, on the held-out split of each. It counts as met only
if it holds against both. The rule is not changed after scoring.

## Disclosures
- The held-out rows (day READMEs 2026-12-24 .. 2027-01-01) were already read by R
  before the rule was fixed. They were not scored before, but they were not unread.
  R also ran a first naive pattern before the rule was recorded.
- Any future change to the readers or the rule is re-checked only on day rows
  created after that change. Rows already seen are not reused as a new held-out set.
- The gold labels were made by the builders: R wrote one set, and the independent
  reviewer of the pack wrote the other. Neither is an outside gold standard.
- R's pack says the hand labels were written before the reader existed. File
  timestamps do not prove this: R's outputs are dated 14:55 and the current
  outcome_retro.py is dated 14:56. This build makes no claim about that order.
- R reported held-out retro 0/16 mismatches and naive 1/16, so naive matched 15/16
  held-out rows. The margin over naive on held-out is one row.
- Totals such as held=37 failed=32 count stated outcomes, not experiments. They
  include earlier versions, sensitivity runs and earlier runs.

## Commit order
Commit 1 holds this file, the code, the tests, LIMITS.md and the label data.
The held-out score runs only after commit 1 is pushed. Commit 2 adds the generated
results, which record commit 1's sha and the ls-remote line from the push step.
