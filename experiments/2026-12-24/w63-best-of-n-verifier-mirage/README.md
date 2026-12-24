# w63-best-of-n-verifier-mirage

Stdlib toy, clean-room, inspired by the idea in arXiv 2612.39507v1 (The Goodhart mirage: how frontier benchmarks
distort rankings and inflate optimization gains); no text, code or figures taken. When best-of-n returns the first
attempt a verifier accepts, a verifier with false accepts makes the official success curve rise faster than the
oracle curve; with no false accepts the two curves coincide.

## Files
- `PREREG.md`: preregistration (commit 1), with sha256 pins for every other commit-1 file.
- `best_of_n.py`: simulation and verdict CLI.
- `audit.py`: informativeness audit, seeds 70001..71000.
- `check_fixtures.py`, `fixtures/`, `pinned/`: 48 fixtures with pinned outputs.
- `mutants.py`: 22 mutants of `best_of_n.py`.
- `commit_order_check.py`: prereg/results commit-order and pinned-file check.
- `test_experiment.py`: unittest suite.
- `results.json`, `SHA256SUMS`, `RESULTS.md`: results (commit 2).

## Run (outputs go to a new empty folder outside this folder)
```
python3 -I -B best_of_n.py --out DIR --seed 3622630203
python3 -I -B audit.py --out DIR
python3 -I -B check_fixtures.py --out DIR
python3 -I -B mutants.py --out DIR
python3 -I -B commit_order_check.py
python3 -B -m unittest test_experiment
python3 -I -B -m unittest discover -s . -p 'test_experiment.py'
python3 -I -B test_experiment.py
sha256sum -c SHA256SUMS
```

## Verdict contract
Exit 0 HEALTHY; exit 1 HOLD or ESCALATE (first stdout token tells which); exit 2 DENY with empty stdout and one
stderr line `DENY <code>: <detail>`.

## Outcome (run seed 3622630203)
H1 HELD (26/75), H2 FAILED (161/600 > 21/80), H3 HELD (-139/600), H4 FAILED (67/600 < 9/80; auxiliary contrast
against the chance reference). H5 HELD (reported only). See `RESULTS.md`.
