# RESULTS: w72-hypothesis-outcome-retro

This is a retro list from a small utility, not a confirmed finding.

## Commit order

Commit 1: `43572a55a8c8ca27ac9fcbf32c4f14c936130f76`

Recorded ls-remote line from the push step:

```
43572a55a8c8ca27ac9fcbf32c4f14c936130f76	refs/heads/2027-01-02/w72-hypothesis-outcome-retro
```

The generator checked only the line format and that its sha equals commit 1. It did not query the remote. See LIMITS.md.

## Inputs

Pinned commit for the day READMEs: `d14c9e353275bf17a1455c172ca2d0ac9666a5ca`.
The day READMEs are read by relative repo path. Git blob SHAs of the day READMEs read:

- `experiments/2026-12-15/README.md`: `7d8a0512a55fc7d4e5ef4d56f7f7d82677a0d854`
- `experiments/2026-12-16/README.md`: `ba5da55d52f00ee89887b782afd7e83a8e44b59c`
- `experiments/2026-12-17/README.md`: `6aa84031f792501aa352541986ac5f22888702dd`
- `experiments/2026-12-18/README.md`: `ce4d171bb17ea7c60e734e6b67b9677c2e9ddccc`
- `experiments/2026-12-19/README.md`: `b6dc8013f2f58870bbc0450b15bb90e7a76ca24a`
- `experiments/2026-12-23/README.md`: `b96ed58149177fa3cd5893fab5fb12ffb69f1e85`
- `experiments/2026-12-24/README.md`: `b877bfe24a207654139edb88daca603312104910`
- `experiments/2026-12-25/README.md`: `326a767a6eed3a60422649c7d2cd14a2c3a4444d`
- `experiments/2026-12-26/README.md`: `956c91d1ab691aac65bd224b2b687bdcf3ba4e79`
- `experiments/2026-12-27/README.md`: `b842ee24d0f8819351175fca61506cc7ff423ec0`
- `experiments/2026-12-28/README.md`: `586bf3e5b113e7e8002b008c3e4bef45d065854f`
- `experiments/2026-12-29/README.md`: `24a99a9d93169f1e871f8ea5a49e0708f5bff931`
- `experiments/2026-12-30/README.md`: `c96592c98478fed6b1019c0ce8755e947cb0be83`
- `experiments/2026-12-31/README.md`: `57e032ba57ab63a2efd11912f627fdff7dc60c02`
- `experiments/2027-01-01/README.md`: `d40afb5b7720b3bfebac133d71ca3b4a1edbd275`

Label files:

- data/r-labels.txt sha256: `83f5890843e899d51d097f68a8d05e3655639380c1d9e8aa06e3f1bdd673a24d`
- reviewer primary label file sha256: `112111f8617b21dc901f304f9f79c1ee3515065bad5123676aa099b8c7d1fa9e`
- data/reviewer-labels.txt (excerpt) sha256: `2eb5683b9d728c57bb5ab079bd9fd28e281f6709011ded12f22f5c71ef4280fd`
- Excerpt rule: excerpt = original minus its first line (a one-line provenance header), dropped only for the word scan; the label content is unchanged.

## Label sets

R labels vs reviewer labels, all 27 rows: 27/27 rows agree.
R labels vs reviewer labels, 25 blind rows: 25/25 rows agree.
The reviewer saw the two 2026-12-31 rows and the rule text before labelling, so 25 rows are blind and 2 are not (see LIMITS.md).

## Scores, all 27 rows

| label set | split | rows | retro mismatches | naive mismatches |
|---|---|---|---|---|
| R labels | dev | 11 | 0 | 3 |
| R labels | held-out | 16 | 0 | 1 |
| R labels | all | 27 | 0 | 4 |
| reviewer labels | dev | 11 | 0 | 3 |
| reviewer labels | held-out | 16 | 0 | 1 |
| reviewer labels | all | 27 | 0 | 4 |

Mismatched rows:

- R labels, dev, retro: none
- R labels, dev, naive: 2026-12-17 mb-placebo-paired-influence; 2026-12-17 w60-prereg-informativeness-gate; 2026-12-18 mb-indexical-memory-merges
- R labels, held-out, retro: none
- R labels, held-out, naive: 2026-12-24 mb-verifier-signal-spec-drift
- reviewer labels, dev, retro: none
- reviewer labels, dev, naive: 2026-12-17 mb-placebo-paired-influence; 2026-12-17 w60-prereg-informativeness-gate; 2026-12-18 mb-indexical-memory-merges
- reviewer labels, held-out, retro: none
- reviewer labels, held-out, naive: 2026-12-24 mb-verifier-signal-spec-drift

## Scores, 25 blind rows

| label set | split | rows | retro mismatches | naive mismatches |
|---|---|---|---|---|
| R labels | dev | 11 | 0 | 3 |
| R labels | held-out | 14 | 0 | 1 |
| R labels | all | 25 | 0 | 4 |
| reviewer labels | dev | 11 | 0 | 3 |
| reviewer labels | held-out | 14 | 0 | 1 |
| reviewer labels | all | 25 | 0 | 4 |

Mismatched rows:

- R labels, dev, retro: none
- R labels, dev, naive: 2026-12-17 mb-placebo-paired-influence; 2026-12-17 w60-prereg-informativeness-gate; 2026-12-18 mb-indexical-memory-merges
- R labels, held-out, retro: none
- R labels, held-out, naive: 2026-12-24 mb-verifier-signal-spec-drift
- reviewer labels, dev, retro: none
- reviewer labels, dev, naive: 2026-12-17 mb-placebo-paired-influence; 2026-12-17 w60-prereg-informativeness-gate; 2026-12-18 mb-indexical-memory-merges
- reviewer labels, held-out, retro: none
- reviewer labels, held-out, naive: 2026-12-24 mb-verifier-signal-spec-drift

Per day (all 27 rows):

- R labels, dev, 2026-12-15: rows=3 retro mismatches=0 naive mismatches=0
- R labels, dev, 2026-12-16: rows=2 retro mismatches=0 naive mismatches=0
- R labels, dev, 2026-12-17: rows=2 retro mismatches=0 naive mismatches=2
- R labels, dev, 2026-12-18: rows=1 retro mismatches=0 naive mismatches=1
- R labels, dev, 2026-12-19: rows=1 retro mismatches=0 naive mismatches=0
- R labels, dev, 2026-12-23: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-24: rows=2 retro mismatches=0 naive mismatches=1
- R labels, held-out, 2026-12-25: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-26: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-27: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-28: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-29: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-30: rows=1 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2026-12-31: rows=2 retro mismatches=0 naive mismatches=0
- R labels, held-out, 2027-01-01: rows=1 retro mismatches=0 naive mismatches=0
- reviewer labels, dev, 2026-12-15: rows=3 retro mismatches=0 naive mismatches=0
- reviewer labels, dev, 2026-12-16: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, dev, 2026-12-17: rows=2 retro mismatches=0 naive mismatches=2
- reviewer labels, dev, 2026-12-18: rows=1 retro mismatches=0 naive mismatches=1
- reviewer labels, dev, 2026-12-19: rows=1 retro mismatches=0 naive mismatches=0
- reviewer labels, dev, 2026-12-23: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-24: rows=2 retro mismatches=0 naive mismatches=1
- reviewer labels, held-out, 2026-12-25: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-26: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-27: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-28: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-29: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-30: rows=1 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2026-12-31: rows=2 retro mismatches=0 naive mismatches=0
- reviewer labels, held-out, 2027-01-01: rows=1 retro mismatches=0 naive mismatches=0

## Retention rule

Rule frozen in commit 1: held-out retro mismatches = 0 AND strictly fewer held-out retro mismatches than naive, evaluated on the 27-row held-out split against R labels and against reviewer labels; met only if it holds against both.

- Against R labels: held-out retro mismatches 0, naive 1, rule met: yes.
- Against reviewer labels: held-out retro mismatches 0, naive 1, rule met: yes.
- Against both label sets: rule met: yes.

## Totals

Retro reader totals: held=37 failed=32. These 69 stated outcomes come from 27 rows, 23 of which state outcomes. They count stated outcomes, not experiments, and include earlier versions, sensitivity runs and earlier runs.

## Disclosures

- The held-out margin over naive is one row: naive matched 15/16 held-out rows against R labels.
- The gold labels were made by the builders (R and the independent reviewer of the pack).
- The held-out rows were already read before the rule was fixed.
- File timestamps do not prove that the labels were written before the reader.
- Harness and data limits are in LIMITS.md.

Implementation complete, not self-verified.
