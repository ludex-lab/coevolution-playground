# mb-placebo-paired-influence

Stdlib toy on synthetic data, built clean-room from the idea in arXiv 2612.23655, "Evidence-Bottleneck Agent for Psychiatric Diagnosis: Measuring and Restricting What Moves the Decision". No paper text, figures or code are reused. This is not a reproduction of the paper.

It is a fresh preregistration of the carry-over FIX 5 from the instruction-drift toy: (a) a hidden penalty table drawn from a seed committed before any results, (b) a control type whose true penalty is 0, and (c) a decision rule stronger than k>=1.

## Design in one paragraph
Five settings (S1..S5), each with four content types and one control type, `placebo_marker`. In each setting the four penalty levels 0.4, 0.8, 1.2 and 1.6 are given to the content types by a permutation drawn from the preregistered `penalty_seed`, and `placebo_marker` always has penalty 0. Each synthetic case has a baseline score, a targeted edit and a matched control edit; both edits carry an edit artifact drawn from the same distribution within a setting and type. The scorer sees only `observations.jsonl` and estimates each type's influence as the mean of (targeted change minus matched control-edit change), with a 95% percentile bootstrap interval. The hidden table is joined with the estimates only afterwards, in the reveal step of `check.py`.

## Results
| setting | hidden top | recovered top | match | control influence | control 95% interval | covers 0 | naive top (targeted only) |
|---|---|---|---|---|---|---|---|
| S1 | symptom_mention | symptom_mention | yes | 0.069267 | [-0.182578, 0.333406] | yes | symptom_mention |
| S2 | symptom_mention | symptom_mention | yes | 0.133995 | [-0.139439, 0.391370] | yes | history_detail |
| S3 | emotional_expression | emotional_expression | yes | 0.026794 | [-0.296003, 0.347424] | yes | emotional_expression |
| S4 | history_detail | history_detail | yes | -0.020881 | [-0.303971, 0.263720] | yes | history_detail |
| S5 | history_detail | history_detail | yes | 0.038899 | [-0.273458, 0.367031] | yes | symptom_mention |

- **H1** (recovered top matches hidden top in at least 4 of 5 settings): 5/5. **HELD.** H1 is a sanity check (≈99% expected to hold), not evidence.
- **H2** (zero-effect control interval covers 0 in all 5 settings): 5/5. **HELD.**
- **FIX 5 decision rule** (H1 and H2): **HELD.**
- Descriptive, not a hypothesis: the naive estimate that uses only the targeted change, without the matched control edit, picks the hidden top in 3/5 settings (S2 and S5 differ).

## How informative the result is (added after review)
- With a working paired scorer, the probability that H1 holds is ≈ 0.987 under the actual penalty gap. At half that gap it is ≈ 0.69. If the recovered top were unrelated to the hidden top, the probability of at least 4 of 5 matches by chance is ≈ 0.016. The naive targeted-only estimate reaches at least 4 of 5 with probability ≈ 0.66.
- So H1 is a sanity check (≈99% expected to hold), not evidence: for a working scorer the outcome was largely predictable before the run.
- H2: with a correct scorer and a truly zero control, the rule that all 5 settings cover 0 holds with probability only ≈ 0.71. An H2 failure would therefore not be very informative, and the H2 result held here depends largely on the generator giving both edit arms the same artifact distribution.
- This repeats the predictable-result weakness of #206, although the hidden table is no longer fixed by hand. A gap chosen from a calculation of how informative the test is, an H2 rule calibrated across the 5 settings, and a fresh seed are deferred to the next preregistration.

## What is shown
- In this synthetic setup, with these seeds, placebo-paired differences recovered the hidden top type in every setting, and the zero-effect control was estimated near 0 with an interval that covers 0 in every setting.
- The scorer ran as a separate process under a file-open audit hook and opened only `observations.jsonl`; it opened neither `SEEDS.json` nor `hidden_table.json`. The tests also check that `score.py` has no reference to those files, and that a mutant scorer which opens either file is detected by `check.py`.
- `commit_order_check.py` checks from git history that the preregistration files (`PREREG.md`, `SEEDS.json`, `generate.py`, `score.py`, `check.py`) were added in one commit before every result file, that their git blobs are unchanged up to HEAD, and that no unlisted path was added to this folder after the prereg commit (paths compared with case-folding). Its tests build scratch histories, including circumvent shapes.

## What is not shown
- The seed and the table are hidden from the scorer only. Both are readable in the repository by anyone, and `penalty_seed` is in the prereg commit itself. Nothing stops a person from recomputing the table.
- Commit order in git shows that the preregistration came first in this branch. It is not an independent external timestamp, and git dates can be set freely.
- The file-open audit hook is a tripwire for accidental reads, not a guarantee. It does not catch: a symlink or hard link whose name ends in `.py` that points to `SEEDS.json` or the table (paths ending in `.py` or `.pyc` are skipped by the detection rule); a file opened through `ctypes` and libc; or a scorer that reconstructs the table from constants without opening any file. The hiding in this PR rests on the pinned, readable `score.py`, which can be inspected directly.
- The penalty levels are well separated (steps of 0.4) and each type has 60 cases, so H1 is not a hard test here; see the section above for the figures. A single seed and a single synthetic generator were used. No language model, real message or clinical data was involved.
- The edit artifact is drawn from the same distribution for both arms by construction, which is what makes the paired difference work. Real edits may not have this property.

## Files
- Prereg commit: `PREREG.md` (hypotheses, thresholds, seeds, pinned sha256 values), `SEEDS.json`, `generate.py`, `score.py`, `check.py`.
- Results commit: `observations.jsonl`, `hidden_table.json`, `estimates.json`, `results.json`, `check.out`, `commit_order_check.py`, `test_toy.py`, `test_commit_order.py`, `README.md`, `SHA256SUMS`.
- `commit_order_check.py`, `test_toy.py` and `test_commit_order.py` were first added in the results commit and are not pinned in the preregistration. Replacing the commit-order check script, widening its path list, or disabling a test would not be caught by the preregistration pins.

## Reproduce
    PYTHONSAFEPATH=1 python3 -B check.py
    PYTHONSAFEPATH=1 python3 -B commit_order_check.py
    PYTHONSAFEPATH=1 python3 -B -m unittest
    sha256sum -c SHA256SUMS
