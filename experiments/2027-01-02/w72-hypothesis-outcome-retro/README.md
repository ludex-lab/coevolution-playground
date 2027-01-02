# w72-hypothesis-outcome-retro

A small retro utility. It reads the result cells of the playground day READMEs (3-column table rows from 2026-12-15 to 2027-01-01, by relative repo path experiments/YYYY-MM-DD/README.md) and prints a retro list of the hypothesis outcomes (H or M labels with HELD or FAILED) each row states, with row-level caveat words. The list is not a confirmed finding.

## Usage

```
PYTHONDONTWRITEBYTECODE=1 python3 -I -B outcome_retro.py [REPO_ROOT] [--from DATE] [--to DATE] [--reader retro|naive]
PYTHONDONTWRITEBYTECODE=1 python3 -I -B score.py
PYTHONDONTWRITEBYTECODE=1 python3 -I -B -m unittest discover -s . -p 'test_*.py'
PYTHONDONTWRITEBYTECODE=1 python3 -I -B commit_order_check.py
```

Bad input prints `DENY: ...` on stderr, nothing on stdout, and exits 2.

## Scores, all 27 rows

| label set | split | rows | retro mismatches | naive mismatches |
|---|---|---|---|---|
| R labels | dev | 11 | 0 | 3 |
| R labels | held-out | 16 | 0 | 1 |
| R labels | all | 27 | 0 | 4 |
| reviewer labels | dev | 11 | 0 | 3 |
| reviewer labels | held-out | 16 | 0 | 1 |
| reviewer labels | all | 27 | 0 | 4 |

## Scores, 25 blind rows

| label set | split | rows | retro mismatches | naive mismatches |
|---|---|---|---|---|
| R labels | dev | 11 | 0 | 3 |
| R labels | held-out | 14 | 0 | 1 |
| R labels | all | 25 | 0 | 4 |
| reviewer labels | dev | 11 | 0 | 3 |
| reviewer labels | held-out | 14 | 0 | 1 |
| reviewer labels | all | 25 | 0 | 4 |

Retention rule (frozen in commit 1): held-out retro mismatches = 0 AND strictly fewer held-out retro mismatches than naive, evaluated on the 27-row held-out split against R labels and against reviewer labels; met only if it holds against both.
- Against R labels: rule met: yes.
- Against reviewer labels: rule met: yes.

## Limits

- This is a retro list, not a confirmed finding.
- The held-out margin over naive is one row: naive matched 15/16 held-out rows against R labels.
- The gold labels were made by the builders.
- The held-out rows were already read before the rule was fixed.
- Totals held=37 failed=32 count stated outcomes, not experiments (69 stated outcomes in 27 rows, 23 rows stating outcomes).
- See LIMITS.md for harness and data limits.

Files: PREREG.md, LIMITS.md, RESULTS.md, results.json, demo.out, day-row.md, data/.
