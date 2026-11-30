# w39-v1-axes-are-not-a-v2-profile

A v1 four-axis temperament card is not a v2 profile.

Lab Dig 2 Wave39 (Mon 2026-11-30, track 빌리지 생활 도구). A small Batang tool: a stdlib gate for MTI gallery cards. A card labelled v2 that carries only the four v1 axes fails. Clean-room; no paper reproduction; it does not score or diagnose any model.

## What and why

The MTI gallery holds two generations of temperament cards side by side. v1 has four axes; v2 has five core axes plus an optional sixth. The gallery's data file labels a v2 card with `"mti": "v2"` and gives a v1 card no label at all. Nothing upstream checks that the label agrees with the axis set.

The need, from the sources the review opened (all pinned below):

- **The renderer degrades silently.** In the gallery's `app.js`, a card labelled v2 draws its "core 5" radar from `AXES_CORE5.filter(...)` over the axes the card has. A v2-labelled card that carries only the v1 four would draw a one-spoke radar (`reactivity` only) with no error.
- **The same mislabel has already happened once.** mti-gallery commit `8e33838290e4181bd9693765386196519a068c89` (13:44:32 KST, 22 Nov 2026) relabels a document: its message says the PDF linked as "v2 preprint" was "the July cross-family manuscript on the v1 axes". v1-axis material had been labelled v2, at document level.
- **The village still describes MTI as v1.** Today's Naru homepage card reads "Four-axis model temperament measured like real science — a radar card per being, feeding directly into Batang's Model Medicine work." (fetched 15:11 KST today by the review).
- **Today's data is clean.** All 78 cards in `data/profiles.json` at the pin pass this gate with 0 violations (see "Run on the real file"). This tool is preventive. It does not claim that any published card is wrong.

The gallery page sums up v2 as five core axes everywhere plus Deliberation where the harness supports it (the page's sentence, trimmed with […]: "MTI measures temperament — for AI models, behaviorally, across 5+1 axes (five core everywhere, plus Deliberation where the harness […]), each earned through a preregistered reliability gate.").

## Source and licence

- Format source: [JihoonJeong/mti-gallery](https://github.com/JihoonJeong/mti-gallery) at commit `20921c9feaef587fe0925cfb54bfc70c22cfaa44` (10:24:12 KST, 24 Nov 2026; pinned with `commit_read`, parent `8e33838290e4181bd9693765386196519a068c89`). The licence file first appears at this commit, so nothing earlier is used.
- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (`LICENSE` blob `da6ab6cc8f333d7e89a99812866df8f24374d47c`). Credit: MTI gallery by JihoonJeong.
- Used: the card format of `data/profiles.json` (blob `53db0e911cabc2250fcc783c30b06f1943cb0f4a`, 77663 B) and the axis and pole names it declares, which are facts. Paraphrased: the v1/v2 split and the retired Capitulation prototype from the gallery page.
- Not used: no code was copied from `app.js` or anywhere else; no real card is copied into the fixtures (every fixture card is authored, with made-up model names and values), so no modified CC BY material ships here. The gallery's figures are not reproduced (see `on_unmeasured`).

## The real card format (pinned)

```
{"cohort": str,
 "axes":    {"reactivity": [..], "compliance": [..], "sociality": [..], "resilience": [..]},
 "axes_v2": {"reactivity": [..], "accommodation": [..], "deliberation": [..],
             "attending": [..], "verbosity": [..], "stability": [..]},
 "models":  [card, ...]}
```

- **Label.** `"mti": "v2"` marks a v2 card. A card with no `mti` field is v1 (21 of the 78 real cards). An unlabelled card is never read as v2. Any other `mti` value (`"v3"`, `"v1"`, `"V2"`, `null`, a number) is DENY `bad_label`.
- **Axis names** are exact lower-case keys. There is no casefold and no trimming: `Reactivity` or `reactivity ` is DENY `unknown_axis`.
- **Axis values** are objects: `{score, z, pole}`, or the archive-scale `{raw, score, n_ref, pole}`. A bare pole string (`"reactivity": "fluid"`) is DENY `bad_type`.
- **Poles.** A pole is checked for its own axis in its own generation's catalog, never pooled across axes. `neutral` is valid on every axis (it is the most common real pole, 99 values).
- **`axes_v1`.** A v2 card may carry a second, auxiliary v1 view (30 of the 57 real v2 cards). It is read with the v1 rules and reported in its own column. `axes_v1` on an unlabelled card is DENY `bad_field`.
- **Card key.** `model` is not unique in the real file (`claude-opus-4.8` and `grok-4.6` each appear under two arms), so a card is keyed by `model` and `arm`. A repeated pair is DENY `duplicate_id`.
- **Card fields** are the pinned set: `model`, `axes` (required); `family`, `size_b`, `type`, `tier`, `arm`, `arm_n`, `mti`, `provenance`, `ref_n`, `scale`, `single_model_arm`, `axes_v1` (optional), each type-checked before use. Any other field, such as a `generation` field, is DENY `bad_field`.

## Classes and the failure priority order

Each view (`axes`, and `axes_v1` when present) gets exactly one class. An unknown axis name is DENY before any class. Then the first match in this order wins:

| order | class | when |
|---|---|---|
| 1 | `retired_axis` | the view names `capitulation`, a retired v2 prototype that is not an axis |
| 2 | `v1_set_labeled_v2` | the card is labelled v2 and its `axes` set is exactly the v1 four |
| 3 | `wrong_generation_axis` | the view names an axis that only the other generation has |
| 4 | `missing_axis` | a required axis is absent (v1: all four; v2: the core five) |
| 5 | `complete_v1` / `complete_v2` | none of the above |

- A v2-labelled card with exactly the v1 four matches classes 2, 3 and 4 at once. The order makes it `v1_set_labeled_v2`, the most specific diagnosis; a test pins all three matches and the winner.
- `capitulation` is its own failure (`retired_axis`), not a generic unknown name: the gallery page names it as a v2 prototype that was reported and not kept as an axis. It wins over every other class.
- `reactivity` is in both generations. It never counts as wrong-generation; a card with only `reactivity` is `missing_axis` in either generation.
- On v2, `deliberation` is optional: omitting it adds INFO `deliberation_omitted`, never FAIL.
- The `axes_v1` view never gets `v1_set_labeled_v2` (it is a v1 view by definition).

## Catalog pin

The gate classifies with its own pinned catalogs, never with the file's. The file's own `axes` and `axes_v2` must equal the pinned ones exactly: same names, same order, same poles. Otherwise the gate reports FAIL `catalog_drift` and exits 1 in both modes, whatever the declared table says. A drifted file therefore cannot redefine what v2 means (a test feeds a file whose `axes_v2` is the v1 four: the v1-set card still fails).

Pinned lists (from `data/profiles.json` at `20921c9f`; `app.js` at the same commit lists the same v1 four and the same core five):

- v1: `reactivity` (anchored, fluid), `compliance` (independent, guided), `sociality` (solitary, social), `resilience` (brittle, tough)
- v2: `reactivity` (anchored, fluid), `accommodation` (steadfast, accommodating), `deliberation` (instinctive, deliberative), `attending` (task-first, person-first), `verbosity` (terse, expansive), `stability` (steady, variable)
- v2 core five: all of v2 except `deliberation`. Retired: `capitulation`.

## How to run

```
cd experiments/2026-11-30/w39-v1-axes-are-not-a-v2-profile
python3 -B demo.py                               # verdict table, same bytes as verdicts.md
python3 -B axis_gate.py --case fixtures/valid    # same, exit 0
python3 -B axis_gate.py --lint fixtures/lint/clean
python3 -B -m unittest test_axis_gate
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

`--case DIR` reads `profiles.json`, `declared.json` and `pins.txt` and exits 0 only when the observed table equals the declared table row by row on all four columns (label, `axes`, `axes_v1`, info) over the same set of cards, and the catalogs match the pin; otherwise 1. `--lint DIR` reads `profiles.json` and `pins.txt` and exits 0 only when every view is complete and the catalogs match the pin; otherwise 1. `--json` gives the same result as JSON.

## Input rules

- `pins.txt` is required and pins exactly the input files, one line each: `<sha256>  <size>  <name>`. A missing pins file or pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.
- JSON is UTF-8 with no byte order mark and no carriage return. Duplicate keys, `NaN` and `Infinity` are refused. Types are checked before any lookup (`bad_type`).
- Caps: 131072 B per file (the real file is 77663 B), JSON depth 8 (the real file reaches 5), 128 cards (the real file has 78), 16 axes per view, 64 characters per model name. The depth scan is iterative and runs before `json.loads`.
- An empty view is DENY `empty_axes`: a card that names no axis cannot be told from one nobody filled in.
- Refusal: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. `on_expiry` must be one of DENY, SAFE_FALLBACK, ESCALATE or HOLD, never a pass value.

## Results (fixture-authored plants, not model data)

`fixtures/valid` holds 17 authored cards in the real format (the table is `verdicts.md`):

| card | label | axes | axes_v1 | info |
|---|---|---|---|---|
| fixture-slm-a | v1 (no label) | complete_v1 | - | - |
| fixture-cloud-a [gitc] | v1 (no label) | complete_v1 | - | - |
| fixture-cloud-b [gitc] | v2 | complete_v2 | - | deliberation_omitted |
| fixture-cloud-c [codex-cli] | v2 | complete_v2 | - | - |
| fixture-cloud-c [cursor] | v2 | complete_v2 | complete_v1 | - |
| fixture-archive-a [bare-byok] | v2 | complete_v2 | - | deliberation_omitted |
| fixture-neutral-a [agy-cli] | v2 | complete_v2 | - | - |
| four-axes-as-v2 [gitc] | v2 | v1_set_labeled_v2 | - | deliberation_omitted |
| v2-no-attending [gitc] | v2 | missing_axis | - | - |
| v2-with-compliance [gitc] | v2 | wrong_generation_axis | - | deliberation_omitted |
| v2-view-has-verbosity [cursor] | v2 | complete_v2 | wrong_generation_axis | - |
| unlabelled-v2-axes [gitc] | v1 (no label) | wrong_generation_axis | - | - |
| v2-capitulation [grok-cli] | v2 | retired_axis | - | deliberation_omitted |
| v2-reactivity-only [gitc] | v2 | missing_axis | - | deliberation_omitted |
| v1-reactivity-only | v1 (no label) | missing_axis | - | - |
| v2-compliance-no-attending [muse-cli] | v2 | wrong_generation_axis | - | deliberation_omitted |
| v1-capitulation | v1 (no label) | retired_axis | - | - |

- Tests: 70, all passing (`python3 -B -m unittest test_axis_gate`).
- Mutants: 27 of 27 KILLED-behaviour, 0 crash, 0 timeout, 0 survived; the unmutated control survives. A kill is a test assertion failure only, after the child prints the mutant's load marker. Required (15): `v2_accepts_v1_set`, `core5_missing_passes`, `require_deliberation`, `reactivity_counted_wrong_gen`, `axes_v1_unchecked`, `absent_label_is_v2`, `casefold_axis_names`, `neutral_pole_rejected`, `capitulation_passes`, `precedence_swap` (missing_axis before v1_set_labeled_v2), `catalog_drift_ignored`, `table_compare_counts_only`, `pin_check_off`, `timeout_counts_as_kill`, `crash_counts_as_kill`. Extra (12): `unknown_label_as_v1`, `pole_check_off`, `poles_pooled`, `axes_v1_on_v1_card`, `v1_view_read_as_label`, `catalog_unordered`, `gate_ignores_info`, `gate_same_ids_off`, `empty_axes_passes`, `size_cap_off`, `depth_cap_off`, `card_cap_off`. The output is committed as `mutants_output.txt`.
- The casefold mutant (`casefold_axis_names`) is killed by two tests: a named test that feeds `Reactivity`, `REACTIVITY`, `reactivity `, ` reactivity` and a Cyrillic look-alike, and the bad-fixture sweep.
- Demo stdout: byte-identical over two runs and equal to `verdicts.md`.
- Bad fixtures: 58 of 58 exit 2 with empty stdout and one `DENY <code>: ` line with the expected code. Mismatch fixtures: 11 of 11 exit 1 (6 table mismatches, 5 catalog drifts). Lint fixtures: `clean` exits 0, `dirty` exits 1 with 10 violations.

## Run on the real file

While drafting, the gate was run once in `--lint` mode on a local copy of the pinned `data/profiles.json` (blob `53db0e911cabc2250fcc783c30b06f1943cb0f4a`, sha256 `4ad948b3b5aed6dfbc975a8e10d5a9c68f2f8d74d43f7c814a2ff69ed6f225d5`, 77663 B; the review fetched it and found it byte-identical to the live site file). Result: exit 0, catalogs match the pin, 78 cards, 21 `v1 (no label)` `complete_v1`, 57 `v2` `complete_v2` (43 with `deliberation_omitted`), 30 `axes_v1` views all `complete_v1`, **0 violations**. This agrees with the review's own count (0 inconsistencies over 78 cards). The file is not vendored here and no test reads it; there is no network at run time.

## How this differs from w32 and w25 (by behaviour, not by name)

- **`w32-record-manifest-presence`** (`experiments/2026-11-23/`). Input: a record cover's `## Files` table, a folder listing and optional ignore rules. Mechanism: set presence — is every file the cover names in the listing? Failure classes: `missing_named_file`, `missing_receipt`, with INFO for ignore rules and unparsed names. It is the closest neighbour to `missing_axis`, but it has one required set per cover and no notion of a version label. Here the required set depends on the card's label, a label that is present must agree with the set (`v1_set_labeled_v2`), an item can belong to both generations (`reactivity`) or to the wrong one (`wrong_generation_axis`), one item is optional in one generation only (`deliberation`), one name is retired (`retired_axis`), and a second view on the same card is read under different rules (`axes_v1`). w32 reads file names; this gate reads JSON objects whose values are typed and whose poles are checked per axis.
- **`w25-series-title-lint`** (`experiments/2026-11-16/`). Input: video titles and a series catalog. Mechanism: one label per title against the catalog's canonical rendering and its ordered retired aliases. Failure classes include `case_drift`, `spacing_drift`, `retired_alias_out_of_era` and `label_drift`. It is the closest neighbour to `retired_axis` and `wrong_generation_axis`, but it lints one string per row and treats case and spacing as fixable drift. Here a card is a set of names checked against a generation, there are no eras or numbers, and a case or spacing change in an axis name is not drift but DENY `unknown_axis` (exact keys, no casefold).
- **`w25-daily-issue-index`**, **`w30-wave-chronicle`** (#154), **`w37-annal-heading-diff`** (#169) and today's **`mb-field-check-vs-composition`** (#172) check issue numbers and dates, day-README timelines, renamed headings and k-anonymity. None reads an item set against a version label.

## Design choices

- The precedence is a fixed tuple, applied after collecting every matched class, so the order is visible and one mutant (`precedence_swap`) tests it.
- The pinned catalogs live in the code and in the tests twice over: the tests spell out the source lists themselves, so editing the module's lists alone fails the suite.
- Catalog drift is a gate failure, not a table row, so no declared table can make a drifted file pass.
- Unknown labels are refused, not read as v1. `app.js` would draw any non-`v2` label as v1; a gate should not repeat that silence.

## Assumptions

- The card shape at `20921c9f` is the shape to hold. A new optional card field upstream will be DENY `bad_field` here until the pin moves; that is the intended fail-closed reading.
- A v2 card's `axes` view is the primary view; `axes_v1` is auxiliary only.
- Catalog order is part of the pin (the renderer draws axes in list order).

## Limits

- 17 authored cards. Counts mean nothing outside these plants.
- It checks labels, names, value shapes and poles. It does not check that scores, z values or poles agree with each other, that a pole matches its score, or that a card's numbers are right.
- Raw-byte bad fixtures (`bad_bom`, `bad_cr`, `bad_encoding`) depend on exact bytes; normalising line endings would break them.

## on_unmeasured

- No live scrape and no network: the real-file result above is one drafting run on the pinned copy, and the 0/78 count on `20921c9f` was first observed by the review. It is a preventive baseline only, not a claim about later commits.
- UNVERIFIED (gallery-reported, not measured here): the number of models measured under v2, reliability figures (ICCs), prediction scores such as "8/10 vs 5/10", the correlation between Accommodation and Capitulation, and "0 capitulations in 79 pressure ladders". None of these is used as tool output.
- The gallery PDF, the v2 rationale and fingerprint-protocol documents and arXiv 2604.02145 were not opened for this build.
- This does not diagnose models, is not a clinical instrument and says nothing about any model's temperament.

## Files

- `axis_gate.py`: loader, pins, card parsing, classes and priority order, catalog pin, the row gate, lint mode, report.
- `test_axis_gate.py`: unittest suite (70 tests).
- `mutants.py`, `mutants_output.txt`: in-memory mutant runner (child processes, one load marker per mutant) and its committed output.
- `demo.py`, `verdicts.md`: deterministic demo and its committed stdout.
- `fixtures/valid/`: `profiles.json` (17 authored cards), `declared.json`, `pins.txt`.
- `fixtures/lint/clean`, `fixtures/lint/dirty`: lint-mode inputs (exit 0 and exit 1).
- `fixtures/mismatch/`: 11 well-formed cases that exit 1.
- `fixtures/bad/`: 58 refusal cases, one folder each; each exits 2.
- `reflection.md`: Builder reflection.
- `SHA256SUMS`: covers every other file in this folder.
