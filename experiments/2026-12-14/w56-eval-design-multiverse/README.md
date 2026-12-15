# w56-eval-design-multiverse

A deterministic, exact-arithmetic gate that asks whether one evaluation conclusion is an artifact of our own evaluation design choices. It expands six design dimensions (score format, score scale, acceptance threshold, fixture order, sample size, per-design decision rule) as a full grid over a fixed synthetic score table, gives every design cell exactly one conclusion, compares each cell's conclusion with the baseline cell's conclusion, counts flips, sweeps one factor at a time and reports per-dimension pair flip rates.

Pure Python 3 standard library. No network, no model or LLM calls, no real or demographic data. Ideas-only clean-room reimplementation; zero copied code; no paper number reproduced.

## Run

```
python3 -B proto.py check FILE
sh run_tests.sh
python3 -B demo.py
```

Exit 0 for HEALTHY, exit 1 for HOLD or ESCALATE (stderr empty), exit 2 for DENY (stdout empty, exactly one stderr line `DENY <code>: <fixed text>`).

## Input (schema `w56-multiverse/1`)

All keys are required and unknown keys are refused. Top level: schema, formats (1..4 ids), items (2..64 of {id, arm "a" or "b", scores: one int 0..100 per format}), dims, band, ratio_floor, healthy_max, escalate_min, on_unmeasured (must be "HOLD"). Rationals are strings such as `"1/10"`.

| dim | level type | meaning |
|---|---|---|
| format | id declared in formats | which synthetic score column is read |
| scale | int 2..100 | bucket count k: b = (raw*k) // 101, value v = b/(k-1) |
| threshold | rational in [0,1] | an item is accepted iff v >= t (equality accepted) |
| order | asc, desc, odd_first | fixture order over ids sorted ascending |
| sample_n | int 1..smaller arm size | only the first n items of each arm in that order are scored |
| rule | rate_gap, ratio_band, mean_gap | the per-design decision rule |

`odd_first` is 0-indexed: `xs[1::2] + xs[0::2]` over ids sorted ascending. Example: ids a,b,c,d,e (indices 0..4) give b,d,a,c,e. The fixture `beh_odd_first_order.json` locks this.

Per cell: r = accepted/n and m = (sum of v)/n per arm. rate_gap: d = r_a - r_b gives A if d > band, B if d < -band, else TIE. mean_gap: the same with m. ratio_band: UNMEASURED if both rates are 0; TIE if min/max >= ratio_floor; otherwise the higher arm.

## Output (accepted documents, 14 lines)

1. `<VERDICT> <reason>`
2. `baseline=<A|B|TIE|UNMEASURED> cells=<n> measured=<n> unmeasured=<n>`
3. `grid_flips=<f/m|n/a> flip_rate=<reduced fraction|n/a>`
4. `reversals=<r/m|n/a>`
5. `sweep_flips=<s/t|n/a>`
6. `interaction=<true|false|n/a>`
7. `most_fragile=<dim|none>`
8. `most_fragile_ties=<dims|none>`
9. to 14. `dim <d> sweep=<s/t|n/a> pairs=<p/t> skipped=<S> pair_rate=<reduced fraction|n/a>` for format, scale, threshold, order, sample_n, rule.

- A flip is a measured non-baseline cell whose conclusion differs from the baseline conclusion. A move from A or B to TIE counts as a flip, and the gate reads `flip_rate`.
- `reversals` counts only A to B or B to A moves over the same measured cells. It is `n/a` unless the baseline is A or B and the grid is fully measured. This differs from W47 (`w47-stopped-state-vs-completion-only`), where a tie is never a flip: here the same word "flip" includes TIE moves, and the stricter count is printed beside it. A reversal-only gate would read HEALTHY robust on scenarios c and e and ESCALATE interaction_only on b (reversal rate 2/19); it is a possible future option and is not used by this gate.
- `interaction=true` iff the grid is fully measured, flips > 0 and sweep_flips = 0; `false` iff the grid is fully measured and that fails; `n/a` otherwise (baseline unmeasured or any non-baseline cell unmeasured). It is independent of the first line, where `fragile` retains precedence over `interaction_only`.
- `pair_rate=n/a` whenever a dimension has 0 measured pairs. `pairs=0/0 skipped=S` with S > 0 means every pair was skipped; S = 0 means a single-level dimension. `most_fragile` ignores n/a dimensions, ties go to the earlier canonical dimension, and `most_fragile_ties` lists every dimension that shares the top rate (including the winner), or `none` exactly when `most_fragile=none`.

## Gate (first match wins; exact comparisons)

1. HOLD baseline_unmeasured
2. HOLD unmeasured_cells (any non-baseline cell unmeasured)
3. HOLD no_alternatives
4. ESCALATE fragile if flip_rate >= escalate_min
5. ESCALATE interaction_only if sweep_flips = 0 and flip_rate > healthy_max
6. HEALTHY robust if flip_rate <= healthy_max
7. HOLD between_bands

Requires 0 <= healthy_max < escalate_min <= 1. A `HEALTHY robust` verdict can coexist with one-factor sweep flips when flip_rate <= healthy_max; this is intended and follows the stated gate (fixture `d10_healthy_with_sweep_flip.json`).

## Conclusions are never combined

Each design cell yields exactly one conclusion. Each cell's conclusion is compared with the baseline cell's conclusion, and flips are counted. Conclusions are never combined, pooled, summed or turned into a head count across cells, designs or judges. Acceptance counts and value sums inside one design are inputs to that design's single conclusion, not combined conclusions. The gate reads a flip fraction, which is flip counting, and no conclusion is converted into a score.

## Caps and bit budget

- `MAX_CELLS = 4096`. Under the level caps (format 1..4, scale, threshold and sample_n 1..6, order and rule 1..3 distinct values) the accepted maximum grid is 4,050 cells (levels 3,5,5,3,6,3); the next refused legal-by-level-caps count is 4,320; exactly 4,096 cannot occur under the level caps; legal-by-level-caps grids reach 7,776 cells and are refused with `grid_too_large`. Fixtures: `grid_4050_accepted.json`, `deny_grid_4320.json`, `deny_grid_7776.json`; the edge is also tested by lowering the constant to 3,888 (accepted) and 3,887 (refused) on `grid_3888_corner.json`.
- `BIT_BUDGET = 32` bits for every exact intermediate (analytic bound 14 bits, hill-climb measured 12 bits). It is tested by lowering the constant.
- The largest-grid test asserts completion and exit code only, never wall-clock time.

## DENY precedence

The single authoritative order is the check order of the code (`PRECEDENCE` in `proto.py`); a unit test asserts this table equals it and that raise sites appear in the source in this order.

| # | stage | codes |
|---|---|---|
| 1 | argv | bad_argv |
| 2 | open | not_regular_file, io_error |
| 3 | size | input_too_large |
| 4 | bytes | bom_rejected, bad_utf8 |
| 5 | depth | too_deep |
| 6 | parse | non_finite, bad_number, duplicate_key, bad_json |
| 7 | shape | bad_schema, unknown_key, missing_field, bad_type |
| 8 | syntax | bad_rational, bad_id |
| 9 | counts | empty_input, count_cap, grid_too_large |
| 10 | identity | duplicate_id, unknown_ref, bad_enum |
| 11 | policy | bad_on_unmeasured |
| 12 | domain | domain_error |
| 13 | arithmetic | bit_budget_exceeded |

Walk rule for the shape and syntax stages: top-level keys in schema order (schema, formats, items, dims, band, ratio_floor, healthy_max, escalate_min, on_unmeasured), list elements in index order, dims in canonical order (format, scale, threshold, order, sample_n, rule). Within one object, unknown keys (in input order) are checked before missing fields (in schema order). The top-level object-type check comes before the schema-value check, and both give `bad_schema` (a top-level list, string, integer, null or boolean is `bad_schema`; a non-object inside the document is `bad_type`). The whole shape stage finishes before the syntax stage starts.

Parse-stage facts (in-stream hooks, so event order decides): `{"a":1,"a":NaN}` gives non_finite; `{"a":1,"a":-5}` gives bad_number; `{"o":{"a":1,"a":2},"b":NaN}` gives duplicate_key (the inner object closes first); `{"a":1.5,"a":2}` gives duplicate_key (floats are deferred and later refused as bad_type); `{"a":1,"a":2}}` gives duplicate_key (the hook fires before the trailing-brace error); `{"a":12345}` gives bad_number; `{"a":01}` gives bad_json; an oversized file with a byte order mark gives input_too_large.

Every DENY prints one fixed ASCII text per code from one table (`DETAIL`); no key, id, value, path, byte count or bit count from the input ever reaches stderr. Fixtures `hostile_*` carry keys with a newline, U+2028, ESC, a lone surrogate escape, U+202E, a 1,000-character key and a CR LF forged line, for `unknown_key` and `duplicate_key` at the top level, in `items[0]`, in `dims` and in `dims.format`. Precedence pair fixtures are `prec_*` (adjacent stages and adjacent codes in a stage) and `walk_*` (walk order); both LOW-1 fixtures are kept.

## Regular-file open (LOW-2)

`os.open(path, O_RDONLY | O_NONBLOCK | O_NOFOLLOW)`, then `os.fstat(fd)` with `stat.S_ISREG` required, then a capped read of at most 65,537 bytes from the same fd, then close. No path-based stat or open. A symlink (ELOOP) and a directory, FIFO or device give `not_regular_file`; other errors, including a NUL byte in an in-process path (ValueError), give `io_error`.

## Verification

`sh run_tests.sh` runs the unit tests (pinned scenarios, all fixtures, fixed stderr template, precedence, LOW-2 cases and a 4,000-iteration path-swap race, caps, bit budget, 600 seeded documents against the independent integer oracle `oracle.py`, invariants, the clean-room and hygiene scans, the day index, the demo transcript) and then `mutants.py`. Its output is `test_output.txt`. `python3 -B demo.py` prints `transcript.md` byte for byte.

## Attribution

- Idea only from arXiv 2612.15599 v1, citation_title "Are Evaluation Outcomes Artifacts of Design Choices? Lessons from Audit Studies of Generative AI Resume Screening" (CC BY-NC-ND 4.0; idea only).
- NeurIPS 2026 oral 138977 and poster 138976 pages (no licence stated).
- Repository microsoft/eval-design-space, code under the Microsoft Research License Terms (read as citation only; nothing cloned, installed or run).
- The arXiv v1 abstract and the NeurIPS page abstract give different evaluation counts and headline rates; no number from either is reproduced here.
- Zero copied code; ideas-only clean-room reimplementation; no real or demographic data; no LLM calls. Scenario tables are synthetic integers chosen by a seeded search for illustration.
