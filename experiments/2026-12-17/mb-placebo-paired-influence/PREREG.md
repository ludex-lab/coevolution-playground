# Preregistration: placebo-paired influence toy with a hidden penalty table (FIX 5, fresh)

Source idea: arXiv 2612.23655, "Evidence-Bottleneck Agent for Psychiatric Diagnosis: Measuring and Restricting What Moves the Decision".
Clean-room stdlib toy on synthetic data only. It is not a reproduction of the paper, and no paper code was used.
The paired control-edit idea is taken from the paper's design. The hidden penalty table and the decision rule are
our own preregistration elements.

This file, SEEDS.json, generate.py, score.py and check.py are committed together in the preregistration commit,
before any observation, estimate or result file exists in the repository.

## Question
Can a scorer that never sees the penalty table recover, from placebo-paired edits, which information type moves a
synthetic decision most, while a zero-effect control type is estimated at about 0?

## Synthetic design
- 5 settings (S1..S5). Each setting has 4 content types: self_label, symptom_mention, history_detail,
  emotional_expression, plus one control type, placebo_marker.
- Hidden penalty table (FIX 5a): for each setting, the 4 penalty levels 0.4, 0.8, 1.2, 1.6 are given to the 4 content
  types by a permutation drawn from `penalty_seed` (SEEDS.json). The permutation differs per setting, so the hidden top
  type is not fixed by construction across settings.
- Zero-effect control (FIX 5b): placebo_marker has true penalty 0.0 in every setting.
- Each case has a baseline score and two edited scores: a targeted edit (content of that type changed, true penalty
  applied) and a matched control edit (same kind of edit, no content change). Both arms carry an edit artifact that is
  drawn from the same distribution within a setting and type, and that differs across settings and types.
- 60 cases per type per setting. Scores are rounded to 6 decimals.
- observations.jsonl holds only setting, type, case, arm, base and edited. It holds no penalty value.

## Seeds (SEEDS.json, committed here)
- penalty_seed 20261217 (hidden penalty table)
- data_seed 51720361 (synthetic scores and edit artifacts)
- bootstrap_seed 8112026 (percentile bootstrap in the scorer; the scorer holds this value as a constant)

## Scorer and hiding
- score.py is run as a separate process with exactly one argument, the observations file. It estimates the influence
  of each type as the mean over cases of (targeted change minus matched control-edit change), with a 95% percentile
  bootstrap interval (2000 resamples).
- The scorer must not read SEEDS.json or hidden_table.json. check.py runs the scorer under a file-open audit hook and
  fails if it opens any data file other than observations.jsonl. The tests also scan score.py for references to the
  seed or table files and to the generator, and run a mutant scorer that reads the table, which must be detected.
- The hidden table is joined with the estimates only in the reveal step of check.py, after scoring.

## Hypotheses and thresholds
- H1: the recovered top type (highest estimated influence among the 4 content types) equals the hidden top type
  (highest penalty) in at least 4 of 5 settings. A tie in either top counts as no match.
- H2: the 95% bootstrap interval of the zero-effect control type placebo_marker covers 0 in all 5 settings.
- FIX 5 decision rule (stronger than k>=1): HELD only if H1 and H2 both hold; otherwise FAILED.
- Each hypothesis is reported on its own as HELD or FAILED. A FAILED result is reported as it is.

## Descriptive comparison (not a hypothesis)
- The naive estimate that uses only the targeted change, without the matched control edit, is reported for comparison.

## Pinned files (sha256)
| file | sha256 |
|---|---|
| `generate.py` | `228178c0e15a826e429b82d22771ea903b1c56b23db12c4e3cb26781afa9b508` |
| `score.py` | `a4967c88ba26a41836055895eee7c979869cbc1a20edde307ef6e91389c2b1fd` |
| `SEEDS.json` | `ac8c6f016766ac7afc909968c2db1475f758f65c1ed3d2a3ac95a25a3fc34422` |
| `check.py` | `4a3602e16c5fc16a742d8b075bcc46dd671f669805e86db121697de1a9e4b177` |

## Reproduce
    PYTHONSAFEPATH=1 python3 -B check.py
    PYTHONSAFEPATH=1 python3 -B commit_order_check.py
    PYTHONSAFEPATH=1 python3 -B -m unittest
