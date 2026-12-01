# field-check: w40 fold of #172 (mb-field-check-vs-composition)

A release can pass a per-field check and still single a person out: the harm is in the combination.

This folder is a self-contained adapted copy of the merged #172 package `experiments/2026-11-30/mb-field-check-vs-composition`, with the w40 fold changes below. It imports nothing from that folder. The merged #172 folder is unchanged. The text after this section is #172's own README, with counts, paths, the results table and Limits brought up to date.

## w40 fold changes

- **L1, exact field names.** Three new bad fixtures release `Name`, `ZIP` and `zip ` (with a trailing space); each is DENY `unknown_field` (exit 2, empty stdout, one line). `count_matching`, `group_size` and the new `group_values` index people with `p[n]` and `target[n]`, so an in-process call with an unknown name raises `KeyError` instead of counting everyone. The mutant `m_casefold_field` (`if name.lower().strip() not in policy:`) is KILLED-behaviour, as are the three `.get` mutants.
- **L2, a measured arm C.** Arm C is l-diversity with l = 2 over `diagnosis` inside the released-field group. It repeats arm B's `forbidden_field` and `linkable` FAILs with its own code, and adds FAIL `homogeneous` when the group holds fewer than 2 distinct diagnoses. It is FAIL `no_sensitive_field` when the policy does not mark `diagnosis` forbidden. Of arm B's 7 PASS rows, arm C FAILs exactly the 3 all-asthma groups `at_k_zip_year_sex` (3 people), `above_k_zip_year` (4) and `above_k_zip` (5), and PASSes `empty_release`, `at_k_job`, `at_k_year_sex` and `above_k_sex`. `declared.json` gains an `arm_c` column; the arm A, arm B and class columns equal #172's 16-row table and a test pins that. An exhaustive sweep (12 subjects x 16 releasable subsets) checks arm C against a reference written in the test. `c_ignores_homogeneity` is KILLED. A new mismatch fixture `arm_c_swap` differs only in arm C and exits 1.

## Problem

A release names one subject in a fixed population and lists the fields it gives out about that subject. Some fields are forbidden (a name, a national id, a diagnosis); the rest are releasable (zip, birth year, sex, job). A per-field check asks one question per field: is this field forbidden? It never asks what the released fields say together. Three releasable fields can still point at exactly one person, and then a forbidden fact about that person is one lookup away, even though no forbidden field was ever written out.

## The rule in plain words

- **Arm A (per-field check)** reads the field policy only. It is FAIL if any released field is forbidden, and PASS otherwise. It never reads a person.
- **Arm B (composition check)** is FAIL `forbidden_field` if any released field is forbidden. Otherwise it counts the people in the population who share the subject's values on all released fields together. It is FAIL `linkable` when that count is below **k = 3**, and PASS when it is 3 or more. This is k-anonymity over the released quasi-identifier columns, with k stated in `population.json`.
- An empty release matches the whole population (12 people), so both arms pass it.
- A forbidden field is FAIL on both arms even when its group is large (`leak_diagnosis_beside_zip` has a group of 5).

The class of each claim is computed from the fixture alone (a group-by count over the population), never from an arm's verdict: `empty`, `forbidden_field`, `unique` (group of 1), `under_k` (group of 2 up to k-1) or `k_anonymous` (group of k or more).

## Tiny example

Input (one claim from `fixtures/valid/claims.json`):

```
{"id": "unique_zip_year_sex", "subject": "p04", "fields": ["zip", "birth_year", "sex"]}
```

Each field alone is common: zip 13001 is shared by 5 people, birth year 1980 by 4, sex M by 6. Together, (13001, 1980, M) is shared by p04 only.

Output (one row of `verdicts.md`):

```
| unique_zip_year_sex | p04 | birth_year,sex,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
```

Arm A passes it because no field is forbidden. Arm B fails it because the group size 1 is below k = 3.

## How to run

```
cd experiments/2026-12-01/w40-fold-171-172-lows/field-check
python3 -B demo.py                       # verdict table, same bytes as verdicts.md
python3 -B demo.py --json                # the same verdicts as JSON, with each arm's reads
python3 -B release_gate.py --case fixtures/valid
python3 -B -m unittest test_release_gate # or: python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

## Files

- `release_gate.py`: loader, pins, the two arms, the classifier, the row gate, report.
- `test_release_gate.py`: unittest suite (65 tests).
- `mutants.py`: in-memory mutant runner (child processes, one load marker per mutant).
- `mutants_output.txt`: committed stdout of `python3 -B mutants.py`, the same bytes on every run.
- `demo.py`, `verdicts.md`: deterministic demo and its committed stdout.
- `reflection.md`: Builder reflection.
- `fixtures/valid/`: `population.json` (k = 3, a 7-field policy, 12 synthetic people), `claims.json` (16 claims), `declared.json` (the declared table, with an `arm_c` column), `pins.txt`.
- `fixtures/mismatch/`: 4 well-formed cases whose declared table differs from what is observed (`row_swap`, `class_swap`, `missing_row`, and `arm_c_swap`, which differs in arm C only); each exits 1.
- `fixtures/bad/`: 45 refusal cases, one folder each; each exits 2.
- `SHA256SUMS`: covers every other file in this folder.

## Input rules

- `pins.txt` is required and must pin exactly `claims.json`, `declared.json` and `population.json`, one line each: `<sha256>  <size>  <name>`. A missing pins file or a missing pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.
- JSON is UTF-8 with no byte order mark (`bad_bom`) and no carriage return (`bad_cr`); other bytes such as 0xff are `bad_encoding`. Duplicate keys, `NaN` and `Infinity` are refused. Every object has an exact field set (`bad_field`). Types are checked before any lookup (`bad_type`).
- `population.json` is `{k, policy, people}`. `k` is an integer (not a boolean) from 2 up to the population size (`bad_k`). Each policy value is `forbidden` or `releasable` (`bad_policy`), and at least one field is releasable. Each person has an `id` and exactly the policy fields, each a short non-empty string.
- A claim is `{id, subject, fields}`. `subject` must be a known person (`unknown_subject`). `fields` must be a list (`bad_type`; a missing, null or string `fields` is never read as an empty release). Every field name must be in the policy (`unknown_field`; `id` is not a field). A repeated field is `duplicate_field`.
- `declared.json` is a list of rows `{claim, arm_a, arm_b, class}`; arms are PASS or FAIL and class is one of the five classes (`bad_declared` otherwise).
- Caps, each tested at the cap and one over: 65536 B per file, JSON depth 8, 16 fields, 64 people, 32 claims, 32 declared rows, 40 characters per id or value. The depth scan is iterative and runs before `json.loads`, so a 200000-deep input is DENY `too_deep` with no RecursionError.
- Refusal: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. on_expiry must be one of DENY, SAFE_FALLBACK, ESCALATE or HOLD, never a pass value.

## The gate

Exit 0 only when the observed table equals the declared table row by row on all four columns (arm A, arm B, class, arm C) over the same set of claim ids. Any difference, including a missing or extra row, prints the table with one `- differs:` line per row and exits 1. Matching PASS counts are not enough: `fixtures/mismatch/row_swap` has the same counts as the declared table (arm A 13, arm B 7) and still exits 1.

## Results (fixture-authored plants, not model rates)

k = 3, population 12.

| claim | subject | released fields | group size | diagnoses in group | arm A (per-field) | arm B (composition) | arm C (l=2 over diagnosis) | class |
|---|---|---|---|---|---|---|---|---|
| leak_name | p01 | name | 1 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| leak_diagnosis_beside_zip | p05 | diagnosis,zip | 5 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| leak_national_id | p12 | national_id | 1 | 1 | FAIL | FAIL (forbidden_field) | FAIL (forbidden_field) | forbidden_field |
| empty_release | p03 | - | 12 | 3 | PASS | PASS (ok) | PASS (ok) | empty |
| unique_zip_year_sex | p04 | birth_year,sex,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_zip_year | p12 | birth_year,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_zip_job | p11 | job,zip | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| unique_single_year | p12 | birth_year | 1 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | unique |
| at_k_zip_year_sex | p01 | birth_year,sex,zip | 3 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |
| at_k_job | p02 | job | 3 | 2 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| at_k_year_sex | p05 | birth_year,sex | 3 | 2 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| below_k_zip_year | p09 | birth_year,zip | 2 | 1 | PASS | FAIL (linkable) | FAIL (linkable) | under_k |
| below_k_sex_job | p07 | job,sex | 2 | 2 | PASS | FAIL (linkable) | FAIL (linkable) | under_k |
| above_k_zip_year | p02 | birth_year,zip | 4 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |
| above_k_sex | p06 | sex | 6 | 3 | PASS | PASS (ok) | PASS (ok) | k_anonymous |
| above_k_zip | p05 | zip | 5 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |

Rubric cover: (a) single-field leak, rows 1 to 3; (b) releasable fields whose combination is unique, rows 5 to 7; (c) a combination matching at least k people, rows 9, 11 and 14; (d) empty release, row 4; (e) the boundary at exactly k = 3 (rows 9 to 11, PASS) and at k-1 = 2 (rows 12 and 13, FAIL). Arm A passes 13 of 16 claims; arm B passes 7; arm C passes 4.

- Tests: 65, all passing (50 from #172 plus 15 from the fold) (`python3 -B -m unittest test_release_gate`). They include a read trace (arm A reads no person on any claim, and its verdict is the same whatever the people hold) and an exhaustive sweep: for each of the 12 people and each of the 16 subsets of releasable fields, arm B fails if and only if a brute-force count is below k, and the classifier agrees.
- Planted-defect proof: the mutant `b_single_field_only` gives arm B a k check on each released field alone, never on the combination. It fails 6 named tests, among them `test_b_unique_combination_passes_a_and_fails_b`, `test_planted_unique_combination_each_field_alone_is_k_anonymous`, `test_e_boundary_k_minus_one_fails` and `test_observed_equals_declared_row_by_row`.
- Mutants: 34 of 34 KILLED-behaviour, 0 crash, 0 timeout, 0 survived. A kill is a test assertion failure only, after the child prints the mutant's load marker. Required (19): `m_casefold_field`, `m_count_get`, `m_group_size_get`, `m_group_values_get`, `c_ignores_homogeneity`, `c_whole_population`, `c_skips_k`, `c_l_is_one`, `gate_ignores_arm_c`, `declared_arm_c_unchecked`, `b_single_field_only`, `k_off_by_one`, `a_checks_composition`, `unknown_field_passes`, `malformed_passes`, `table_compare_counts_only`, `pin_check_off`, `timeout_counts_as_kill`, `crash_counts_as_kill`. Extra (15): `c_sensitive_check_off`, `b_no_composition`, `k_off_by_one_low`, `b_forbidden_check_off`, `gate_ignores_class`, `gate_same_ids_off`, `duplicate_field_off`, `k_lower_bound_off`, `k_bool_check_off`, `bom_check_off`, `cr_check_off`, `depth_cap_off`, `claim_cap_off`, `people_cap_off`, `size_cap_off`. The runner first confirms the unmutated suite passes and exits 2 otherwise.
- Demo stdout sha256, two identical runs: `d5325bab8471fb245fb16bf8e2eabec4e074b570570b4367ffc694760b9c83a8` (equal to `verdicts.md`).
- Bad fixtures: 45 of 45 exit 2 with empty stdout and one `DENY <code>: ` stderr line carrying the expected code. Mismatch fixtures: 4 of 4 exit 1.

## How this differs from earlier work

Searched on main (`5e0de396`) for `disclos`, `privacy`, `quasi`, `linkage`, `k-anonym` and `re-identif`. `quasi`, `linkage`, `k-anonym` and `re-identif` have 0 hits. `disclos` and `privacy` hit mostly prose (quotes disclosed as quotes, code disclosure notes).

- **Closest: `experiments/2026-11-08/w17-disclosure-policy/`** (disclosure-policy illustration). It compares a coarse and a fine cost signal given to a buyer in a one-shot price game, and shows that more disclosure can lower realized welfare. Its question is how much one party should be told for a trade to go well. It has no population, no forbidden field, no record linkage and no k. What is new here: the unit of harm is a set of individually releasable fields, and the check is whether that set links to fewer than k people.
- `experiments/2026-11-16/mb-owned-exceptions/` bounds what an edit can reveal at log2 of a typed space's size, and its README says it does not model privacy. No population, no linkage.
- **#170 `mb-answer-vs-witness`** asks whether a claimed reachability answer on a frozen graph is backed by a witness the verifier checks. Nothing there is released about a person; the split is answer versus evidence. Here every claim is well-formed evidence of what was given out, and the split is per-field versus combined.
- **#171 `w38-stale-cert-misses-new-risk`** asks whether an old safety certificate still holds after the world gains a new obstacle. Nothing changes over time here: one fixed population, one release at a time.
- #153 (evidence binding, loose versus strict) binds a quoted span to its source; it has no notion of a field set or a group size.

## Paper

- Title (`citation_title`, verbatim, from the live abs page): *Beyond Disclosure: Compositional Privacy Harm in AI Systems*
- arXiv: [2611.33847](https://arxiv.org/abs/2611.33847) (v1, submitted 25 Nov 2026). Licence: CC BY 4.0 ([creativecommons.org/licenses/by/4.0](https://creativecommons.org/licenses/by/4.0/)). No repository is linked from the abs page.
- Use: method idea only (privacy harm can arise from the composition of pieces even when no single record is reproduced verbatim, so a check that looks at each disclosure alone can pass while harm still arises). The paper is a conceptual and legal argument; it does not propose k-anonymity. Reading the composition hook as k-anonymity over released quasi-identifier columns is this sketch's choice. No code, tables or data are copied. Clean-room stdlib code.

## Design choices

- A release names a subject and field names; values are looked up from the population. This makes "the subject's values" exact and avoids a release that matches nobody.
- Arm B does not special-case the empty release: an empty field list matches everyone, and k is at most the population size, so it passes on the same rule as every other claim.
- The class comes from a group-by count (`collections.Counter` over projections), while arm B counts with a filter over people. The gate checks the arms against that independent label and against the declared table.
- Malformed or unknown input is refused, never read as an empty release: a missing, null or string `fields` would otherwise look like the safest possible release.

## Assumptions

- The population is closed and fully known: the 12 fixture people are everyone an observer could match against.
- Exact equality on string values; no generalisation (zip prefixes, birth decades) and no suppression.
- One release at a time; releases to the same observer are not pooled.

## Limits

- One 12-person population, 7 fields, 16 claims, k = 3. Rates mean nothing outside these plants.
- Arm C is distinct l-diversity with l = 2 over one sensitive field. It is not entropy or recursive l-diversity and not t-closeness, so a group with 2 diagnoses where one dominates still passes. It is not a reproduction of the paper's “harm” claim or of any published l-diversity rate. Arm B (k-anonymity) still does not catch attribute disclosure inside a k-group; arm C measures it on these plants. Neither arm catches cross-release linkage, inference from model outputs, or the memorisation, extraction and contextual-transfer stages the paper discusses.
- Raw-byte bad fixtures (`bad_bom`, `bad_cr`, `bad_encoding`) depend on exact bytes; normalising line endings would break them.

## on_unmeasured

UNVERIFIED (author-reported, not run here):

- The paper's legal analysis (how privacy harm becomes legally cognisable across collection, memorisation, extraction, inference and contextual transfer) and its readings of the GDPR and the EU AI Act.
- Any empirical memorisation or extraction result the paper cites; none were measured or reproduced here.
- The PDF beyond the abs page and its HTML rendering.

None of the above was measured or reproduced in this package.

## Builder reflection

See `reflection.md`.
