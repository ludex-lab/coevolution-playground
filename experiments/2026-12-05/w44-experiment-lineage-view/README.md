# w44-experiment-lineage-view

Lab Dig 2 Wave44. A who-names-whom view of the experiments history, built from pinned README bytes and not from memory. `lineage.py` reads a case directory (a few experiment READMEs, each pinned by sha256, plus a table of landed experiments), finds every name of a landed experiment inside them, and lists each edge as `ok`, `cites_later`, `unresolved`, `unmapped` or `HOLD order_unknown`.

Idea only, clean-room: *Search Pathology Diagnosis for Automated Discovery*, arXiv [2612.05687](https://arxiv.org/abs/2612.05687) v1, arXiv nonexclusive-distrib 1.0; no text, figure, table, data or code is taken from it, and this line is the only place it is named in full. Stdlib only, system `python3 -B`, offline at run time, no clock or randomness in any output.

**Claim tested.** A plain-text mention of an earlier experiment is still a named neighbour, and a mention of a later experiment is not a parent. A reader that counts only backticked names misses real edges; a reader that treats a bare `#N` as an edge invents them.

## What is here

| file | role |
|---|---|
| `lineage.py` | strict loader, pin check, name finder, order classes, declared-table gate, report, CLI |
| `test_lineage.py` | unittest suite (70 tests) |
| `demo.py`, `transcript.md` | the report for the real-bytes case and the synthetic plants; stdout equals `transcript.md` |
| `mutants.py`, `mutants_output.txt` | in-memory mutants and their recorded output |
| `run_tests.sh`, `test_output.txt` | the test script (run from the repository root) and its recorded output |
| `fixtures/real/` | real bytes of two landed READMEs, `landed.json`, `prefixes.json`, `pins.txt`, `declared.txt` |
| `fixtures/synthetic/` | the planted cases (`plants`) and a small base case; every file is marked SYNTHETIC |
| `fixtures/deny/` | one case per DENY code; `EXPECTED.json` names the code, `args` holds extra arguments |
| `fixtures/mismatch/` | five well-formed cases whose declared table is wrong (exit 1) |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file in this folder |

## Inputs and schemas

A case directory holds exactly these inputs (keys must be exact; an unknown key is DENY `unknown_key`):

| file | shape |
|---|---|
| `landed.json` | `{"experiments":[{"slug":str,"date":"YYYY-MM-DD","pr":int}]}`; slug is lowercase hyphenated (max 80), date is a real calendar date (the day folder), pr is an int from 1 to 999999, not a bool; slugs are unique; the list is not empty |
| `prefixes.json` | `{"slug_prefixes":[str]}`; each entry is the exact first hyphen part of a slug (`mb`, `w30`, `01`), 1 to 8 lowercase letters or digits, unique |
| `pins.txt` | one line per README: `<sha256>  <repo path>` (two spaces), path `experiments/<date>/<slug>/README.md`, lowercase hex, one final newline, no blank line, no duplicate |
| `experiments/<date>/<slug>/README.md` | the pinned bytes; UTF-8, no carriage return, at most 1 MiB; the slug must be in `landed.json` with that date |
| `declared.txt` | the declared edge table, see below |

`landed.json`, `prefixes.json` and `declared.txt` are at most 64 KiB; JSON has no duplicate key, no `NaN` or `Infinity`, no BOM, nesting at most 6.

## What counts as a name, and an edge

1. **Whole token.** A name has the shape `wNN-...`, `mb-...` or `NN-...` (at least one more hyphen part, and at least one letter after the prefix) and is delimited by anything except `A-Z a-z 0-9 _ -`. So `mb-foo-bar-baz` is one name and is not `mb-foo-bar`; dates such as `2026-11-21` and ranges such as `11-15..11-21` are not names.
2. **Backticks, plain text, or a path all count.** A name is an edge whether it stands in backticks, in plain words, or as a path segment (`experiments/<date>/<slug>/...` or `<slug>/README.md`). The path-slug rule matters on real bytes: #154 names `mb-evidence-binding` only inside a path on line 54.
3. **A pull request is an edge only through its number.** `PR #N` (capital `PR`, one space, `#`, N from 1 to 999999 without a leading zero) and `pull/N` count, and only when N is the `pr` of exactly one landed entry; the edge goes to that slug. A bare `#N`, `build #1` and `(#154)` are never edges. An `N` that no landed entry has, or that two entries share, is `unresolved` (shown as `PR#N`).
4. **Self names are ignored.** A README naming its own slug, or its own PR number, adds nothing.
5. **Prefix map.** A name whose first hyphen part is not in `prefixes.json` is `unmapped`, even when its slug is landed. A mapped name that is not in `landed.json` is `unresolved`.
6. **Order.** Landing order is the declared pair `(date, pr)`: the cited experiment is `ok` when its pair is smaller than the citing one, `cites_later` when it is larger, and `HOLD order_unknown` when the pairs are equal (same day and same PR number). PR number is only a proxy for order within a day; the real merge time is not read.
7. **Only `ok` is an edge.** `cites_later`, `unresolved`, `unmapped` and `HOLD order_unknown` are flagged, listed under their own heading, never counted in "Built on by", and HOLD is never a success.

## Declared table and exits

The observed table is one line per row, `<citing> <class> <cited>`, sorted by citing, then cited, then class. `declared.txt` is the same format. The tool compares the two row by row, in order, so a swap of two rows with equal contents still differs.

- **Exit 0**: the observed table equals the declared table. A graph is clean when every row is `ok`; flagged rows must be declared to match, and an undeclared flag is a mismatch.
- **Exit 1**: the tables differ (stdout carries the report and the differing rows).
- **Exit 2**: DENY. Stdout is empty and stderr is one line `DENY <code>: <detail>`.

DENY codes (all of them):

| code | when |
|---|---|
| `missing_input` | a required input or pinned README is absent or unreadable, the case directory is missing, or no case was given |
| `bad_json` | malformed content in any input: JSON syntax, type, range, duplicate key or slug, missing key, bad `pins.txt` or `declared.txt` line, non-UTF-8, carriage return, oversize, a symbolic link, a pinned README that is not a landed experiment of that date, a bad `--timeout` value |
| `unknown_key` | an unknown key in `landed.json` or `prefixes.json`, an unknown option, or an extra argument |
| `pin_mismatch` | a README's sha256 differs from its pin (one flipped byte is enough) |
| `unpinned_input` | a file under `experiments/` that `pins.txt` does not list |
| `timeout` | the wall-clock budget ran out |

`TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. A timeout is DENY; no other expiry outcome exists. `--timeout SECONDS` changes the budget; `--timeout 0` is the deterministic timeout fixture. The mutant runner uses the same setting, and there a timeout or a crash is reported as such and is never counted as a kill.

## Real bytes

`fixtures/real/` holds two README files copied byte-exact from the Origin repository at main `0f4e6c53ce6659592b33ad2c7ca0b38010095a33`, pinned by sha256 and by git blob id in the tests:

| file | blob | bytes | sha256 |
|---|---|---|---|
| `experiments/2026-11-21/w30-wave-chronicle/README.md` (#154) | `d2d605a0...` | 7938 | `29166e448deb5715255c116c5e8320baa558a994f27c123b505bd266847d3158` |
| `experiments/2026-11-28/w37-annal-heading-diff/README.md` (#169) | `388ed720...` | 9166 | `63d32ae3d6ded9bb8821d741c8c9419d05c084aaafcfc44fd6d259c92f038b76` |

Expected edges, declared before the run: #154 names exactly `w20-fidelity-audit` and `w25-daily-issue-index` (plain text, line 11) and `mb-evidence-binding` (path slug, line 54); #169 names `w30-wave-chronicle`, `w25-daily-issue-index` and `mb-forecast-or-already-known` (backticks, lines 113 to 115), and its `(#154)` is not an extra edge. So `w30-wave-chronicle` is built on by `w37-annal-heading-diff`.

`landed.json` there lists six experiments, each confirmed from Origin at that main: the slug and day folder from the directory listing or the pull request file list, the number from the merged pull request.

| slug | date | pr |
|---|---|---|
| `w20-fidelity-audit` | 2026-11-11 | 116 |
| `w25-daily-issue-index` | 2026-11-16 | 140 |
| `mb-evidence-binding` | 2026-11-21 | 153 |
| `w30-wave-chronicle` | 2026-11-21 | 154 |
| `mb-forecast-or-already-known` | 2026-11-28 | 168 |
| `w37-annal-heading-diff` | 2026-11-28 | 169 |

Every other number in the fixtures is synthetic and says so.

## Planted cases (`fixtures/synthetic/plants`, 15 rows)

All slugs, days and PR numbers there are invented (`w90-...`, PR numbers from 1 and 9001). One plant per rule: plain-text mention, backtick mention, path slug, later citation (`cites_later`), unresolved name, unmapped prefix (`w91-`, `01-`), whole token (`mb-foo-bar-baz` is not `mb-foo-bar`), self name and self PR, same-day order by PR, same-day same-PR HOLD, `PR #N` and `pull/N` through the map, an unmapped `PR #4242`, an ambiguous `PR #9005`, and the non-edges `build #1` and a bare `#9003`.

## How to run

From the repository root (the form the committed output was recorded in):

```
bash experiments/2026-12-05/w44-experiment-lineage-view/run_tests.sh
```

From this folder:

```
python3 -B demo.py                                    # equals transcript.md
python3 -B -m unittest                                # 70 tests
python3 -B mutants.py                                 # 26/26 KILLED-behaviour, control survives
python3 -B lineage.py fixtures/real                   # exit 0
python3 -B lineage.py fixtures/deny/timeout --timeout 0   # DENY timeout, exit 2
sha256sum -c SHA256SUMS
```

Each output is run twice and compared with `cmp`.

## Mutants

`mutants.py` mutates one module in memory at a time and runs the suite in a fresh child `python3 -B` that prints `PROBE_LOADED <name>` after confirming the mutated module is the one the tests import. The unmutated control runs first and must survive. 26 mutants, 13 of them required: `backtick_only`, `bare_n_as_edge`, `drop_path_slugs`, `later_counts_as_parent`, `unresolved_counted`, `substring_match`, `self_edge`, `unmapped_pr_counted`, `order_unknown_counted`, `pin_check_off`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `probe_unchecked`. A crash or a timeout is never a kill.

## How this differs

- **#154 (`w30-wave-chronicle`)** turns day-README index rows into a dated timeline and diffs two snapshots. It never opens a per-experiment README and has no edges between experiments. Here the input is experiment READMEs and the output is who names whom.
- **#169 (`w37-annal-heading-diff`)** pairs headed entries across two snapshots of one corpus. Here there is one snapshot and the relation is between different experiments; there is no rename class.

## Limits and on_unmeasured

- Whether a named neighbour really influenced the later work is not measured: a "not a remake of X" line names X as a contrast, and the tool cannot tell contrast from influence. Every edge is a mention.
- The paper's redundant-rediscovery detector is out of scope and not built here, and nothing in this folder reproduces any detector, dataset or figure from the paper; all of that is UNVERIFIED and not opened beyond the title and licence.
- Landing order is `(date, pr)`, a declared proxy; real merge times, force changes and edits made after merge are not read.
- Any count over a live `experiments/` tree or a live git log, and any README not copied into a pinned case, is not measured.
- Names outside the three prefix shapes (`wNN-`, `mb-`, `NN-`) are not looked for.
- The synthetic plants prove the rules, not the experiments history; the real case covers two READMEs and six landed entries only.

Implementation is complete; verification is the review's step.
