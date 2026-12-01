# mb-not-used-elsewhere-is-not-unused

"Not used elsewhere" is not "unused". A reverse lookup that only asks whether another module refers to a declaration can call it deletable while its own module still uses it.

Morning Brief 2026-12-01 (Tue), Papers & Code pick #1. Method sketch only; not a reproduction.

## Why

Deciding that a declaration can be deleted is a reverse lookup: for each declaration, who refers to it? In the authors' words: "Deciding that a declaration is unused, and can be deleted, is a reverse lookup: it is only as reliable as the forward links it is built from." A lookup built only from cross-file links answers a narrower question ("is it used elsewhere?") and a delete based on that answer can break the build.

This package makes that gap a test. An authored use-index lists named modules, their declarations, and every use (which declaration's body refers to which), including uses inside the same module. Two arms read the same index:

- **Arm A (not used elsewhere)** marks a declaration `still_used` only when some use comes from **another** module. It never reads a same-module use.
- **Arm B (full use-index)** marks it `still_used` when any declaration other than itself that will still exist after the change uses it. Same-module uses count. A user inside a deleted module counts only when it is *held* (see (v)): the change cannot remove it without breaking something that survives. Arm B FAILs the delete whenever the declaration is used anywhere that will still exist.

Both arms mark a declaration listed in `roots` (an entry point such as the main statement) `still_used`. That way the only difference between the arms is how far each one looks for uses.

## Paper

- Title (`citation_title`, verbatim): *"Not Used Elsewhere" Is Not "Unused" in a Lean Formalization of the Riemann Hypothesis: Reverse Lookup Against the Compiled Index, Based on Eduinformatics*
- arXiv: [2611.37167](https://arxiv.org/abs/2611.37167). Authors: Takamatsu, Murakami, Matsumoto and co-authors. Licence: arXiv non-exclusive distribution 1.0. No repository is listed on the abs page.
- Use: the idea only (a use-scope gap in a reverse lookup). No text is copied beyond the one short quote above, no code, no data. No Lean, no proof assistant, no Riemann Hypothesis tree: the modules and names here are authored stand-ins. Clean-room stdlib code, no network, no model calls.

## How to run

From this folder, with system Python and the standard library only:

```
python3 -B demo.py                          # verdict table, same bytes as verdicts.md
python3 -B demo.py --json                   # the same verdicts as JSON
python3 -B use_gate.py --case fixtures/valid
python3 -B -m unittest                      # or: python3 -B -m unittest test_use_gate
python3 -B mutants.py                       # same bytes as mutants_output.txt
sha256sum -c SHA256SUMS
```

## Input

`index.json` (exact field sets; anything else is DENY):

```
{"modules": [{"name": "primes", "declarations": ["sieve_step", "sieve", ...]}, ...],
 "uses": [{"user": "primes.sieve", "used": "primes.sieve_step"}, ...],
 "deleted_modules": ["scratch", "legacy"],
 "roots": ["main_thm.statement"]}
```

- Module names are lower-case (`[a-z][a-z0-9_]*`), declaration names are identifiers (`[A-Za-z_][A-Za-z0-9_]*`), and a reference is exactly `module.decl`. Names are case-sensitive: `primes.bound` and `primes.Bound` are two declarations. There is no casefold and no trimming. A reference to an undeclared name (including a case-changed one) is DENY `unknown_decl`.
- `deleted_modules` names the modules removed by the same change. `roots` are entry points; a root inside a deleted module is DENY `root_deleted`.
- `declared.json` is the hand-written expected table: one row per declaration with `decl`, `class`, `arm_a`, `arm_b`.
- `pins.txt` pins `declared.json` and `index.json` (`<sha256>  <size>  <name>`). A missing pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.

## Classes

The class comes from the index and the held set alone, never from an arm. "Surviving" means outside the deleted modules, or held inside one. First match wins:

| order | class | when |
|---|---|---|
| 1 | `root` | listed in `roots` |
| 2 | `cross_module_use` | used by a surviving declaration in another module |
| 3 | `same_module_use` | used by another surviving declaration in its own module |
| 4 | `deleted_module_only` | used, but every user other than itself sits in a deleted module and is not held |
| 5 | `self_only` | its only use is itself |
| 6 | `unused` | no use at all |

## Planted cases and decisions

| declaration | class | arm A | arm B | case |
|---|---|---|---|---|
| `primes.sieve_step` | same_module_use | deletable | still_used | (i) used only in its own module |
| `primes.sieve` | cross_module_use | still_used | still_used | (ii) used from another module |
| `primes.prime_count` | cross_module_use | still_used | still_used | used both ways (class order) |
| `primes.old_bound` | unused | deletable | deletable | (iii) truly unused |
| `primes.bound` | unused | deletable | deletable | (iii), case twin of `Bound` |
| `primes.Bound` | cross_module_use | still_used | still_used | case-sensitive names |
| `primes.gcd_rec` | self_only | deletable | deletable | (iv) self-reference only |
| `zeta.euler_product` | cross_module_use | still_used | still_used | used by the root |
| `zeta.dirichlet_rec` | same_module_use | deletable | still_used | self-reference plus a same-module use |
| `zeta.partial_sum` | deleted_module_only | still_used | deletable | (v) only user is in a deleted module |
| `zeta.even_aux` | same_module_use | deletable | still_used | mutual recursion (limit, see below) |
| `zeta.odd_aux` | same_module_use | deletable | still_used | mutual recursion |
| `scratch.try_sum` | unused | deletable | deletable | inside the deleted module |
| `scratch.try_helper` | deleted_module_only | deletable | deletable | (v) used only inside the deleted module |
| `scratch.probe` | cross_module_use | still_used | still_used | held: used by the root from inside a deleted module |
| `primes.leaf` | cross_module_use | still_used | still_used | used by a held declaration (two rounds) |
| `primes.legacy_hook` | deleted_module_only | still_used | deletable | (v) only user sits in the second deleted module |
| `zeta.sieve` | cross_module_use | still_used | still_used | bare-name twin of `primes.sieve`, which uses it |
| `zeta.tail` | same_module_use | deletable | still_used | case twin of `Tail`, which uses it |
| `zeta.Tail` | same_module_use | deletable | still_used | case twin of `tail` |
| `zeta.probe_feed` | cross_module_use | still_used | still_used | used only by the held `scratch.probe` |
| `zeta.tail_sum` | cross_module_use | still_used | still_used | user module `scratchpad` shares a prefix with deleted `scratch` |
| `legacy.old_sum` | self_only | deletable | deletable | self-reference inside a deleted module |
| `legacy.bridge` | cross_module_use | still_used | still_used | held: used by the root |
| `legacy.core_step` | same_module_use | deletable | still_used | held only through `legacy.bridge` (second round) |
| `scratchpad.note` | unused | deletable | deletable | prefix-overlapping module that survives |
| `main_thm.statement` | root | still_used | still_used | entry point |

Counts (27 declarations): arm A deletable 14, arm B deletable 9; A deletable but B still_used 7 (`sieve_step`, `dirichlet_rec`, `even_aux`, `odd_aux`, `tail`, `Tail`, `core_step`); A still_used but B deletable 2 (`partial_sum`, `legacy_hook`).

**(iv) Self-reference: decided as not used.** A self-reference alone does not hold a declaration alive. Deleting `gcd_rec` deletes its body, and its body is the only place it is used, so after the delete no reference to it is left. Arm B says `deletable` (`SELF_USE_HOLDS = False` in `use_gate.py`). A self-reference never hides another use: `dirichlet_rec` refers to itself and is also used by `euler_product`, so arm B says `still_used`.

**(v) Use from a module being deleted: a fixed point.** A user inside a deleted module is gone after the change only if the change can really remove it. A declaration in a deleted module is *held* when some user other than itself is outside the deleted modules or is itself held. The held set is the least fixed point of that rule: start empty, add every declaration that the rule now holds, and repeat until nothing changes. Declarations in deleted modules that only use each other do not hold each other. On arm B a use counts when its user is outside the deleted modules or held; a use from an unheld declaration in a deleted module does not count.

`zeta.partial_sum` is used only by `scratch.try_sum`, which nothing holds, so arm B says `deletable` while arm A, which counts any other-module use, says `still_used`. `primes.legacy_hook` is the same case in the second deleted module. Arm B is not just a stricter arm A: here it is the less conservative one, and correctly so. The reverse direction is planted and is where the fixed point matters: `scratch.probe` and `legacy.bridge` are used by the root, so they are held in round 1; `legacy.core_step` is used only by `bridge`, so it is held in round 2; and what they use (`zeta.probe_feed`, `primes.leaf`) stays `still_used`. A single pass would stop after round 1 and call `primes.leaf` removable while `core_step`, which the change cannot remove, still uses it (`fixtures/mismatch/single_pass_declared`, mutant `fixed_point_single_pass`).

**How a held declaration is reported.** A held declaration still gets its row, marked `(deleted module, held)`, and arm B says `still_used`. The gate does not fail on it: the table is still correct. The summary names every held declaration (`held back inside a deleted module (the delete set must shrink): scratch.probe, legacy.bridge, legacy.core_step`): the module delete as proposed would break the build, and the change must leave these declarations in place or remove their users first.

**Safety check.** After the arms run, the gate takes every declaration arm B calls `deletable` as removed, plus nothing else, and looks for any use `u -> t` with `u` other than `t`, `u` not removed and `t` removed. Any such use fails the gate (exit 1, listed as `- unsafe: ...`); the valid fixture reports 0. Because a held declaration is never removed, this holds even when all arm B deletable declarations go in one step.

## Gate

- `--case DIR` exits 0 only when the observed table equals `declared.json` row by row on `class`, `arm_a` and `arm_b`, over the union of declaration names, and the safety check finds no use of a removed declaration. Otherwise it exits 1. A row swap that leaves the verdict counts equal still exits 1 (`fixtures/mismatch/row_swap`).
- Malformed, unreadable or unpinned input: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`.
- `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. DENY is the only on_expiry value the gate accepts; any other value is DENY `bad_config` before input is read. An expiry never passes.
- Caps, each tested at the cap and one over: 65536 B per file, JSON depth 6, 32 modules, 256 declarations, 1024 uses. The depth scan is iterative and runs before `json.loads`.

## Checks

- Tests: 75, all passing. They include an exhaustive sweep over small worlds: two modules, three declarations, all 512 subsets of the 9 possible uses, each with no module, `n` or `m` deleted, and a second sweep with two deleted modules and roots. Both arms and the class are checked against a reference written separately in the test: the held set there is a breadth-first reachability from surviving declarations back through deleted-module declarations, not the fixed-point loop. An independent oracle (nothing that stays uses anything removed; nothing held without a user) is run over the valid fixture, every mismatch fixture and 400 seeded random worlds (seed 20261201), and it rejects the r1 rule on the review's revert case.
- Mutants: 36 of 36 KILLED-behaviour, 0 crash, 0 timeout, 0 survived; the unmutated control survives. A kill is a test assertion failure after the child prints the mutant's load marker; a crash or timeout never counts as a kill. Required (15): `same_module_ignored`, `cross_module_ignored`, `self_ref_policy_flip`, `table_compare_counts_only`, `casefold_names`, `deleted_module_use_counted`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `self_by_bare_name`, `self_casefold`, `last_deleted_only`, `deleted_prefix`, `class_deleted_before_self`, `fixed_point_single_pass`, `r1_rule_deleted_users_gone`. Extra (21): `first_deleted_only`, `class_ignores_held`, `unsafe_uses_empty`, `gate_ignores_unsafe`, `a_reads_same_module`, `a_skips_deleted_users`, `roots_ignored`, `class_order_swap`, `self_class_beats_deleted`, `gate_exit_on_mismatch`, `gate_same_ids_off`, `gate_ignores_class`, `deny_exit_one`, `on_expiry_unchecked`, `unknown_decl_ignored`, `deleted_unknown_module_passes`, `root_in_deleted_passes`, `pin_check_off`, `size_cap_off`, `depth_cap_off`, `use_cap_off`. The output is committed as `mutants_output.txt` and is byte-identical on rerun.
- Demo: stdout is byte-identical over two runs and equal to `verdicts.md`.
- Bad fixtures: 54 of 54 exit 2 with empty stdout and one `DENY <code>: ` line carrying the expected code. Mismatch fixtures: 11 of 11 exit 1, including `case_revert`, the review's revert case, which r1 passed.
- Raw-byte bad fixtures (git blob of `index.json`, sha256): `bad_bom` `6bd3d03d3b9d529aa87423d559b2adcd45c0dc12` (`a3a4b47e…87ea`), `bad_cr` `17a9938fa55b82ed4f33c978cc34d05437794cd8` (`450ffa52…4713`), `bad_encoding` `e0b4bc755809550a7d14158e09cd2d45223c5d4c` (`3307e266…f91d`). If line endings are ever normalised, `bad_cr` changes and its pin check fails first.
- `SHA256SUMS` covers every other file; `sha256sum -c SHA256SUMS` passes. No `.pyc` or `__pycache__`.

## How this differs

Checked against what each earlier package reads, how it decides, and what it can fail, not only against its name:

- **#122 `w21-unused-contradiction`** (`experiments/2026-11-12/`). Input: an agent episode trace of belief, act, evidence, flag and repair steps, with hand-declared contradiction labels. Mechanism: a labelled contradiction must be consumed by a later repair that removes the contradicted state, with no re-assertion afterwards. Failure classes: `task_not_done`, `unused_contradiction`, `reasserted_after_repair`, `flag_without_repair`. There, "unused" means evidence nobody acted on, and steps are ordered in time. Here there is no trace and no time: a static use-index, and the question is how far a reverse lookup looks for uses of one declaration.
- **#169 `w37-annal-heading-diff`**. Input: two markdown snapshots. Mechanism: entries matched in three exact passes by a heading grammar. Classes: added, removed, edited, renamed, moved. A `removed` there is an observed difference between snapshots. Here a delete is proposed, nothing is compared across snapshots, and the test is whether anything still refers to the declaration.
- **#170 `mb-answer-vs-witness`**. Input: reachability claims on frozen directed graphs, each with a path or closed-set witness. Mechanism: arm A checks the answer against a key; arm B has the review's verifier check the witness. The use-index here is also a graph, but no path is searched and no witness is checked: each arm counts direct in-edges, and the arms differ only in which edges they read (other module only, or every surviving user except self).
- **#171 `w38-stale-cert-misses-new-risk`**. Input: a certificate of safe cells and a world before and after a new obstacle. Classes: `fresh`, `repaired`, `stale_misses_new_risk`, `still_valid_outside`. That package asks whether an old proof survives a change in the world. Here nothing was issued earlier: one present index, one proposed delete, and the gap is a narrow lookup scope.
- **#172 `mb-field-check-vs-composition`**. Input: a 12-person population, a policy and released field sets. Mechanism: per-field check against k-anonymity over the combination (k = 3). Classes: `forbidden_field`, `unique`, `under_k`, `k_anonymous`. No people, fields or group sizes here, and no combination effect: one declaration and the scope of its uses.
- **#173 `w39-v1-axes-are-not-a-v2-profile`**. Input: MTI gallery cards. Mechanism: a version label checked against the card's axis-name set, with a failure priority order. Classes include `retired_axis`, `v1_set_labeled_v2`, `wrong_generation_axis`, `missing_axis`. The class order and case-sensitive exact names follow the same house style, but there is no version label here and nothing is checked against a catalog. What is checked is who refers to whom.

## Design choices

- The class is computed from the index by its own function, not from either arm, so a declared table can disagree with an arm without the class hiding it.
- Roots are honoured by both arms, so the planted A/B splits come only from use scope.
- A wrong row is a FAIL (exit 1); only unreadable or malformed input is DENY (exit 2).
- The test file writes out the planted table by hand, so editing the fixtures alone fails the suite.

## Assumptions

- The use-index is complete and exact: every reference in every body is listed once. The gate cannot see a use the index leaves out. That gap is the paper's point about forward links, and it is not measured here.
- A module in `deleted_modules` is removed in the same change as the declarations judged deletable.

## Limits

- 27 authored declarations in 6 modules. Counts mean nothing outside these plants.
- Arm B reads direct uses only. Mutual recursion with no outside user (`even_aux`, `odd_aux`) is reported `still_used`, which is conservative: both could be deleted together. Finding dead cycles needs a reachability pass from the roots, which is out of scope.
- Outside the deleted modules, arm B reads direct uses: a declaration used only by another deletable declaration (`zeta.tail_sum`, used by `scratchpad.note`) is reported `still_used`. That is conservative, never unsafe: removing every arm B deletable declaration together leaves no use of a removed one (the safety check).
- No build is run and no proof is checked.

## on_unmeasured

UNVERIFIED (author-reported, not run or reproduced here):

- Of 454,574 declarations that no other file uses, 96.5% are used inside their own file.
- A deletion based on "not used elsewhere" broke the build and had to be partly reverted.
- The formalization is described as about 175,000 files, with a compiled index at commit `e497a66`. Neither the tree nor that index was opened.

None of these figures was measured in this package.
