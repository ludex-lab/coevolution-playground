# LIMITS: w72-hypothesis-outcome-retro

This file is written in commit 1 and is not produced by the generator.

## What the output is
- The output is a retro list made by a small utility. It is not a confirmed finding.
- The held-out margin over naive is one row: naive matched 15/16 held-out rows.
- The gold labels were made by the builders (R, and the independent reviewer of
  the pack), not by an outside gold standard.
- The held-out rows were already read before the rule was fixed. The check shows
  how the readers read these 27 rows; it does not show general accuracy.
- Totals count stated outcomes, not experiments (69 stated outcomes in 27 rows,
  23 rows stating outcomes, if the locked run confirms R's counts).
- Caveat flags are word matches over the whole row and are not tied to one hypothesis.

## Harness limits
- The locked run is executed from a local copy of the commit-1 files laid out like
  the repo, not from a fresh checkout made by the generator. The day READMEs it
  reads must be present at experiments/YYYY-MM-DD/README.md in that layout.
- The ls-remote line is produced by the push step and handed to the generator as a
  file. The generator does not query the remote. It checks only that the line has
  the form <40 hex><TAB>refs/heads/<branch> and that its sha equals --commit1.
  It does not check the branch name, and it does not show by itself when the push
  happened.
- commit_order_check.py does not use git. It compares regenerated files byte for
  byte with the files in the folder.

## Day README limits
- The reader reads the day READMEs already on main by relative repo path,
  experiments/YYYY-MM-DD/README.md, for 2026-12-15 .. 2027-01-01. The pinned
  commit is d14c9e353275bf17a1455c172ca2d0ac9666a5ca, and results.json and
  RESULTS.md record the git blob SHA of each day README read. The day READMEs
  are not in SHA256SUMS.
- If a later commit edits an old README, regenerated output may differ; the recorded blob SHAs are the reference.

## Label limits
- data/reviewer-labels.txt is a line excerpt of the reviewer's primary label file.
  - reviewer primary label file sha256:
    112111f8617b21dc901f304f9f79c1ee3515065bad5123676aa099b8c7d1fa9e
  - excerpt sha256:
    2eb5683b9d728c57bb5ab079bd9fd28e281f6709011ded12f22f5c71ef4280fd
  - excerpt = original minus its first line (a one-line provenance header),
    dropped only for the word scan; the label content is unchanged.
- The dropped header says, in substance, that the reviewer wrote the labels
  before reading R's labels, R's outputs and R's exploration record.
- The reviewer saw the two 2026-12-31 rows (a sample excerpt of the retro output
  in the pack) and the rule text before labelling, so 25 rows are blind and 2 are
  not. Scores are reported for all 27 rows and for the 25 blind rows.
- The claim that labels were written before the reader is not made here; file
  timestamps do not prove it (outputs dated 14:55, outcome_retro.py dated 14:56).
