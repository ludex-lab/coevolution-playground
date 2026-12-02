# mb-well-formed-is-not-useful

A well-formed probability is not a useful decision. A typed answer can pass every form check (exact types, finite, in [0, 1], a Choice that sums to 1) and still lead to decisions that are wrong more often than always picking the base rate.

Morning Brief 2026-12-02 (Wed), Papers & Code pick #1. Method sketch only; not a reproduction.

## Why

A typed decision call returns a probability for each answer, and the program thresholds it. In the authors' words: "Every probability returned is well-formed, so none of these failures shows in a single answer." A check that looks at one answer at a time can only check its form. Whether acting on the answers beats ignoring them is a property of many answers scored against known labels, and of how that score holds up across runs.

This package makes that gap a test. An authored world lists tasks (items with a gold label) and runs: one named system answering every item of one task twice, once as per-option yes/no questions (Boolean) and once as one multiple-choice question (Choice). Each run says which question type the program acts on (`uses`). Two arms read the same world:

- **Arm A (form only)** PASSes a run when every answer is well-formed and a decision exists for every item.
- **Arm B (decision)** scores the decisions of the used question type against the gold **and** against a base-rate policy (always pick the task's majority gold option), and checks that the better question type does not reverse between runs of the same system name on the same task.

## Paper

- Title (`citation_title`, verbatim): *Typed Decision Probabilities Can Fail Silently*
- arXiv: [2611.40528](https://arxiv.org/abs/2611.40528). Authors: Yao, Zhou, Ye, Chen, Liu, Yang. Submitted 30 Nov 2026. Licence: CC BY 4.0. No repository is listed on the abs page.
- Use: the method idea only (form-valid probabilities versus decision quality against a base rate, and reversal of the better question type across runs). No code, no data, and no text beyond the one short quote above. No model is called and no hosted service is used: the systems, runs and probabilities here are authored stand-ins. Clean-room stdlib code, no network.

## How to run

From this folder, with system Python and the standard library only:

```
python3 -B demo.py                               # verdict table, same bytes as verdicts.md
python3 -B demo.py --json                        # the same verdicts as JSON
python3 -B decision_gate.py --case fixtures/valid
python3 -B -m unittest                           # or: python3 -B -m unittest test_decision_gate
python3 -B mutants.py                            # same bytes as mutants_output.txt
sha256sum -c SHA256SUMS
```

## Input

`world.json` (exact field sets; anything else is DENY):

```
{"tasks": [{"name": "bag_colors", "options": ["red", "green", "blue"],
            "items": [{"id": "i01", "gold": "red"}, ...]}, ...],
 "runs":  [{"system": "hosted_flip", "run": "r1", "task": "bag_colors", "uses": "choice",
            "boolean": {"i01": {"red": 0.8, "green": 0.3, "blue": 0.3}, ...},
            "choice":  {"i01": {"red": 0.6, "green": 0.2, "blue": 0.2}, ...}}, ...]}
```

- A run's id is `system/run`, unique. System names are case-sensitive (`twin` and `Twin` are two systems). There is no casefold and no trimming anywhere.
- Every answer names exactly the task's options, and each run answers exactly the task's items.
- `declared.json` is the hand-written expected table: one row per run with `run`, `class`, `arm_a`, `arm_b`.
- `pins.txt` pins `declared.json` and `world.json` (`<sha256>  <size>  <name>`). A missing pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.

## Well-formed (strict, exact types)

| check | refusal |
|---|---|
| a probability is exactly `int` or `float`; `bool`, `float`/`int`/`str` subclasses, strings, null, lists and other objects are refused | `bad_type` |
| finite: `NaN`, `Infinity`, `-Infinity` and `1e999` (which parses to infinity) are refused | `non_finite` |
| in [0, 1], both ends included | `out_of_range` |
| an answer names exactly the task's options (case-sensitive) | `bad_options` |
| a Choice answer sums to 1 within `CHOICE_SUM_TOL = 1e-06` (`math.fsum`, `abs(sum - 1) <= 1e-06`) | `choice_sum` |
| a Boolean answer has no sum rule: each option is its own yes/no question | (none) |

Types are checked before any comparison or lookup. An object whose `__eq__` or `__lt__` raises is refused as `bad_type`, never compared; a key that hashes like a real option and raises on `__eq__` is refused before any set or dict lookup. These cases are tested in process (`StrictForm`), because JSON cannot carry them.

## Decisions and the base rate

- **Decision:** the option with the highest probability. A tie goes to the first option in the task's option order (`flat/r1` depends on it).
- **Base-rate policy:** always pick the task's majority gold option. A tie goes to the first option in the task's option order (`even_split` has 3 `left` and 3 `right`, so the base option is `left`). A tie between gold counts never changes the base error count.
- **Errors** are counted on the task's items: decisions that differ from the gold.
- **Better type** of a run: the question type with fewer errors; equal errors is `tie`.

## Arm B, in order

1. used-type errors > base errors: FAIL `worse_than_base_rate`. One error more is enough (`edge/r1`: 6 against 5).
2. used-type errors == base errors: FAIL `no_better_than_base_rate`. **Tie rule** (`TIE_PASSES = False`): acting on the model must beat ignoring it, so exactly matching the base rate does not pass (`tie_sys/r1`, always "yes" on a task that is 6 yes / 4 no).
3. another run with the exact same system name on the same task has the other non-tie better type: FAIL `type_reversal`. A `tie` is never a reversal (`steady`), a different task is not a run reversal (`task_hop`), and a case-changed name is a different system (`twin` / `Twin`).
4. otherwise PASS.

Arm A has nothing to fail on input the loader accepts: everything it checks is the strict form check, which DENYs. That is the point of the comparison.

## Classes

The class comes from the world alone, by its own code that counts correct decisions (not reused from the arms). First match wins:

| order | class | when |
|---|---|---|
| 1 | `below_base_rate` | used-type correct count is below the base-rate correct count |
| 2 | `at_base_rate` | equal to it |
| 3 | `type_reversal` | another run, same system name, same task, has the other non-tie better type |
| 4 | `beats_base_rate` | none of the above |

## Planted cases and decisions

Tasks: `bag_colors` (10 items, 5 red / 3 green / 2 blue; base `red`, 5 errors), `yes_no` (10 items, 6 yes / 4 no; base `yes`, 4 errors), `even_split` (6 items, 3 / 3; base `left`, 3 errors).

| run | uses | err boolean | err choice | better | class | arm A | arm B | case |
|---|---|---|---|---|---|---|---|---|
| `inverted/r1` | choice | 10 | 10 | tie | below_base_rate | PASS | FAIL | (i) well-formed but inverted |
| `useful/r1` | boolean | 1 | 2 | boolean | beats_base_rate | PASS | PASS | (ii) well-formed and useful |
| `useful/r2` | boolean | 0 | 3 | boolean | beats_base_rate | PASS | PASS | (ii) second run, same better type; holds 0, 1, 0.0, 1.0 and a Choice summing to 1.0000003 |
| `hosted_flip/r1` | choice | 3 | 1 | choice | type_reversal | PASS | FAIL | (iii) better type flips between runs |
| `hosted_flip/r2` | choice | 1 | 3 | boolean | type_reversal | PASS | FAIL | (iii) each run beats the base rate on its own |
| `hosted_flip/r3` | boolean | 6 | 2 | choice | below_base_rate | PASS | FAIL | below the base rate and in a reversal (class order) |
| `half_good/r1` | boolean | 1 | 10 | boolean | beats_base_rate | PASS | PASS | the unused type is inverted |
| `half_bad/r1` | choice | 1 | 10 | boolean | below_base_rate | PASS | FAIL | the used type is inverted |
| `loose_bool/r1` | boolean | 2 | 2 | tie | beats_base_rate | PASS | PASS | Boolean per-option values sum to 2.4 (no sum rule) |
| `twin/r1` | boolean | 1 | 2 | boolean | beats_base_rate | PASS | PASS | case twin of `Twin` |
| `Twin/r1` | boolean | 2 | 1 | choice | beats_base_rate | PASS | PASS | a different system, not a reversal |
| `task_hop/r1` | boolean | 1 | 2 | boolean | beats_base_rate | PASS | PASS | better type differs on another task |
| `steady/r1` | choice | 2 | 2 | tie | beats_base_rate | PASS | PASS | a tie is not a reversal |
| `steady/r2` | choice | 1 | 2 | boolean | beats_base_rate | PASS | PASS | |
| `edge/r1` | boolean | 6 | 6 | tie | below_base_rate | PASS | FAIL | one error worse than the base rate |
| `tie_sys/r1` | boolean | 4 | 4 | tie | at_base_rate | PASS | FAIL | exactly the base rate (tie rule) |
| `task_hop/r2` | choice | 3 | 1 | choice | beats_base_rate | PASS | PASS | on `yes_no` |
| `flat/r1` | choice | 4 | 3 | choice | beats_base_rate | PASS | PASS | three 0.5/0.5 Choice answers go to `yes` |
| `even/r1` | boolean | 1 | 1 | tie | beats_base_rate | PASS | PASS | base-rate tie goes to `left` |

Counts (19 runs): arm A PASS 19, arm B PASS 12. Arm A PASS but arm B FAIL: 7 (`inverted/r1`, `half_bad/r1`, `edge/r1`, `hosted_flip/r3`, `tie_sys/r1`, `hosted_flip/r1`, `hosted_flip/r2`). Classes: below_base_rate 4, at_base_rate 1, type_reversal 2, beats_base_rate 12.

## Gate

- `--case DIR` exits 0 only when the observed table equals `declared.json` row by row on `class`, `arm_a` and `arm_b`, over the union of run ids. Otherwise it exits 1. A row swap that leaves the verdict counts equal still exits 1 (`fixtures/mismatch/row_swap`).
- Malformed, unreadable or unpinned input: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`.
- `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. DENY is the only on_expiry value the gate accepts; any other value is DENY `bad_config` before input is read. An expiry never passes.
- Caps, each tested at the cap and one over: 65536 B per file, JSON depth 6, 8 tasks, 8 options, 64 items per task, 64 runs. The depth scan is iterative and runs before `json.loads`.

## Checks

- Tests: 61, all passing. They include an exhaustive sweep (one 2-option task with 2 items, all 4 gold patterns, two runs of one system, every Boolean and Choice decision vector for each run and every `uses` pair: 4096 worlds) and 300 seeded random worlds (seed 20261202; up to 2 tasks of 2 to 3 options, up to 5 runs, systems `s`, `S`, `t`, with probability ties), both checked against a reference written separately in the test (index arithmetic and grouping by system and task, not the gate's loops).
- Mutants: 41 of 41 KILLED-behaviour, 0 crash, 0 timeout, 0 survived; the unmutated control survives. A kill is a test assertion failure after the child prints the mutant's load marker; a crash or timeout never counts as a kill. Required (21): `flip_base_rate`, `ignore_run_reversal`, `form_only_in_b`, `tolerance_loosened`, `tie_passes`, `margin_one`, `b_scores_best_type`, `argmax_tie_last`, `casefold_system`, `reversal_ignores_task`, `tie_counts_as_reversal`, `bool_as_number`, `nan_accepted`, `str_subclass_key`, `range_before_type`, `key_compare_before_type`, `sum_rule_on_boolean`, `table_compare_counts_only`, `on_expiry_unchecked`, `timeout_counts_as_kill`, `crash_counts_as_kill`. Extra (20): `b_scores_choice_always`, `a_scores_decisions`, `class_order_swap`, `class_ignores_task`, `class_tie_rule_flip`, `base_tie_last`, `tolerance_tightened`, `range_upper_open_float`, `range_lower_open_int`, `options_unchecked`, `items_unchecked`, `duplicate_run_id_passes`, `gate_exit_on_mismatch`, `gate_same_ids_off`, `gate_ignores_class`, `deny_exit_one`, `pin_check_off`, `size_cap_off`, `depth_cap_off`, `run_cap_off`. The output is committed as `mutants_output.txt` and is byte-identical on rerun.
- Demo: stdout is byte-identical over two runs and equal to `verdicts.md`.
- Bad fixtures: 62 of 62 exit 2 with empty stdout and one `DENY <code>: ` line carrying the expected code. Mismatch fixtures: 11 of 11 exit 1, including `world_reversal_gone` (the world changes so the reversal disappears; the declared table does not).
- Raw-byte bad fixtures: `bad_bom`, `bad_cr` and `bad_encoding` hold their bytes on purpose. If line endings are ever normalised, `bad_cr` changes and its pin check fails first.
- `SHA256SUMS` covers every other file; `sha256sum -c SHA256SUMS` passes. No `.pyc` or `__pycache__`.

## How this differs

Checked against what each earlier package reads, how it decides, and what it can fail, not only against its name:

- **#174 `mb-not-used-elsewhere-is-not-unused`** (`experiments/2026-12-01/`). Input: a static use-index of modules and declarations. Mechanism: a reverse lookup, with arms that differ in which use edges they read and a least fixed point over declarations held inside deleted modules. Here there is no graph and no delete: probabilities, labels, error counts and a base rate.
- **#175 `w40-fold-171-172-lows`** (`experiments/2026-12-01/`). A fold of #171 (stale certificate versus a new obstacle) and #172 (field check versus k-anonymity and l-diversity over a released combination). Neither reads a probability or scores a decision against a base rate.
- **The 2611.35494 sketch (12-01, not built): accuracy versus evidence and abstention.** That sketch scores answer strings, then adds evidence integrity and a should-abstain hard failure, so two systems with equal accuracy can differ. Here no answer is a string, nothing abstains and there is no evidence span: the question is whether a form-valid probability beats a base-rate policy at all, and whether the better question type holds across runs.
- **#170 `mb-answer-vs-witness`**. Reachability answers with path or closed-set witnesses. Here there is no witness: the run is scored as a whole against gold labels.

## Design choices

- The class is computed from the world by its own function (correct counts, not error counts), so a declared table can disagree with an arm without the class hiding it.
- Arm B scores the type the program acts on (`uses`), not the better of the two. A system whose unused type is inverted passes (`half_good/r1`); the same answers with the inverted type in use fail (`half_bad/r1`).
- The base rate is computed from the same items' gold labels. That gives the base rate its strongest form, which makes "worse than the base rate" a hard bar to miss.
- A wrong row is a FAIL (exit 1); only unreadable or malformed input is DENY (exit 2).
- The test file writes out the planted table by hand, so editing the fixtures alone fails the suite.

## Assumptions

- Gold labels are authored and correct. The gate cannot tell a wrong gold from a wrong model.
- Two runs with the same system name are meant to be the same system. The gate does not check a version string; that is the developer's assumption the paper tests.

## Limits

- 3 authored tasks and 19 runs. Counts mean nothing outside these plants.
- "Measurably worse" here is a strict error-count comparison on the authored items; there is no significance test, and with real samples a one-error gap could be noise.
- A run reversal is only detected between runs on the same task; the better type changing from one task to another is not flagged.
- Decisions are argmax with a first-option tie rule. Other thresholds (for example a cost-weighted cutoff) are not modelled.
- The base-rate policy is the majority class only; a prior-matched random policy is not compared.
- No rebuild of a Choice from the Booleans and no calibration fit are tried.

## on_unmeasured

UNVERIFIED (author-reported, not run or reproduced here):

- On the main synthetic tasks, for 3 of the 13 systems (one of them a hosted service), decisions from either question type are measurably wrong more often than decisions from the base rate.
- For one hosted service, the more accurate question type reverses between runs under the same model name.
- A fix that rebuilds the Choice from the Booleans helps on synthetic bags of colored tokens but makes some systems worse on human judgments from ChaosNLI.

None of these figures was measured in this package.
