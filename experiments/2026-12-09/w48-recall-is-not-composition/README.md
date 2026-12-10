# w48-recall-is-not-composition

Lab Dig 2, 2026-12-09, T2. Idea only from arXiv [2612.13022](https://arxiv.org/abs/2612.13022), *Encode Alone, Compose Together: Private Depth and the Composition Gap in Latent Multi-Agent Communication* (CC BY 4.0). This is a clean-room toy, not a reproduction: no model, no latent or KV-cache mechanism, no number from the paper. The workers, cards, tasks and answers are SYNTHETIC and invented.

**Question.** When workers hand off facts and a reader combines them, a check that only asks "did the reader cite every fact it needed?" can pass an answer that combines those facts wrongly. Does scoring recall and composition separately catch what a recall-only check misses, without flagging clean answers or merely being stricter on everything?

**Headline, in this toy, with these fixtures.** On the 18 pinned tasks, the recall-only arm (A) passes all 7 planted `compose_wrong` tasks and the recomputing arm (B) flags all 7, so the metric B catches - A catches is 7 tasks. Neither arm flags any of the 8 clean tasks, and both flag the 2 `recall_missing` controls. The pinned set is a regression pin (its verdicts are written in `expected.json`), not an independent sample; the seeded generator below varies the fixtures.

## Files

| file | role |
|---|---|
| `check.py` | parsers, DENY codes, arm A, arm B, CLI |
| `tasks.json` | the only source of each task's required keys, operator, unit and tolerance; sha256 `5a6b3afa23da777a58cf8ebac83361c24f4a79d711836566b0fa1330c56463e3` |
| `cards/amber.json`, `cards/birch.json`, `cards/cedar.json` | fact cards `{worker, key, value, unit}` from 3 invented workers |
| `reader_outputs.json` | authored reader answers `{task, cited_keys, answer}` |
| `expected.json` | declared verdicts for both arms (the regression pin) |
| `robustness.py`, `robustness_output.txt` | seeded generator of 300 tasks; the recorded output is checked by a test and by `run_tests.sh` |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `test_check.py` | unittest suite (35 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 24 mutants of `check.py` and the runner, plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `fixtures/expected_wrong.json` | a declared table with one deliberately wrong row |
| `fixtures/deny/` | 34 bad-input cases over 12 codes (exit 2); the directory name is `<code>__<variant>` |
| `fixtures/README.md` | the SYNTHETIC label |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file, including `tasks.json` |

## Inputs

- `tasks.json` declares, per task, `id`, `operator` (`sum`, `product` or `bridge`), `keys` (the required card keys; for a bridge, the chain in order), `unit` and `tolerance` (`{amount, unit}`, the unit equal to the task's). It is pinned separately from the reader outputs: its sha256 is above and in `SHA256SUMS`.
- `cards/*.json`: one file per worker, each card `{worker, key, value, unit}`. Unit `link` marks a bridge card whose value names the next card's key; unit `factor` marks a dimensionless multiplier.
- `reader_outputs.json`: one `{task, cited_keys, answer}` per task. A reader output that carries `keys`, `required_keys`, `operator`, `unit` or `tolerance` is refused with `DENY task_file_mismatch`; any other extra field gives `DENY unknown_key`.

## Verdicts

| verdict | arm A (recall only) | arm B (`check.py`) |
|---|---|---|
| `OK` | every required key is cited | every required key is cited, the cited cards agree on unit, and the answer equals the recomputation from the cited cards within the declared tolerance (inclusive) |
| `ESCALATE recall_missing` | a required key is not cited | same, checked first |
| `ESCALATE compose_wrong` | never | every key cited, units agree, but the answer differs; the line prints answer, expected and the signed difference with its unit |
| `HOLD unit_mismatch` | never | the cited required cards disagree on unit, or disagree with the task's unit (a product needs exactly one dimensioned card, the rest `factor`; a bridge is judged on its end card) |
| `DENY <code>` | malformed input: exit 2, empty stdout, one stderr line | same |

The recomputation is arithmetic on the cited cards for the task's required keys: `sum` adds them, `product` multiplies them, `bridge` follows the link cards from the first key to the numeric end card. Decimal values are exact (`decimal.Decimal`). A cited card that is not required is not used.

## Pinned fixtures: a regression pin

| group | tasks | arm A | arm B |
|---|---|---|---|
| planted compose_wrong | 7: sum off by +1, sum off by about 10%, bridge answered with a decoy depot, kg sum with each term rounded to 0.1 (+0.050 kg against a 0.01 kg tolerance), a kg sum answered as a gram count (2625 for 2.625 kg), product off by about 10%, parts sum off by 2 against a tolerance of 1 | 0 flagged | 7 flagged |
| clean | 8: sums, products and 2- and 3-card bridges, including answers exactly at the tolerance (+0.01 kg, -1 part) and an extra cited card | 0 flagged | 0 flagged |
| recall control | 2: a sum and a bridge with one required key uncited, the numbers themselves correct | 2 flagged | 2 flagged |
| unit control | 1: grams and kilograms added as raw numbers | 0 flagged | `HOLD unit_mismatch` |

Metric: B catches - A catches on the planted compose_wrong tasks = 7 - 0 = 7 tasks. The recall control shows arm B is not just stricter on everything: on the tasks where recall fails, both arms agree. These verdicts are written as literals in `expected.json`; `check.py --expect` exits 1 if any differs (`fixtures/expected_wrong.json` shows it).

**Self-report control.** A reader output that declares its own required keys, operator or tolerance is refused (`DENY task_file_mismatch`, 3 fixtures). A test edits `tasks.json` (drops `crate.north` from `r-sum-missing`; changes `c-product-price` to `sum`) and the verdicts change; the same fields injected into already-parsed reader outputs leave every verdict of both arms unchanged, because the evaluator reads keys and operator from the task only.

## Robustness: a seeded generator

`robustness.py` builds 300 synthetic tasks with seed 20261209 (mixed sum / product / bridge, units credits, parts and kg, tolerances 0 or 1 whole unit and 0.01 or 0.05 kg) with their own cards, serializes them to JSON and runs them through `check.py`'s own parsers and both arms. Reader outputs are clean (answer moved by -tol, 0 or +tol), planted compose errors (off by exactly 1 whole unit, off by 10%, or a bridge answered with a decoy card's value), or recall plants (one required key uncited).

| measure | arm A (recall only) | arm B (recompute) |
|---|---|---|
| planted compose_wrong flagged (all 142 planted) | 0/142 (0.0%) | 118/142 (83.1%) |
| planted compose_wrong flagged (118 outside the declared tolerance) | 0/118 (0.0%) | 118/118 (100.0%) |
| planted error within the declared tolerance (24), flagged | 0/24 (0.0%) | 0/24 (0.0%) |
| false flags on clean tasks (137) | 0/137 (0.0%) | 0/137 (0.0%) |
| recall_missing flagged (21) | 21/21 (100.0%) | 21/21 (100.0%) |

Reading it:

- Arm B flags every planted composition error that lies outside the task's declared tolerance (118 of 118) and none of the 137 clean tasks; arm A flags none of the 142 planted composition errors.
- 24 of the 70 off-by-one plants fall inside a declared tolerance of 1 whole unit, so by the task's own definition they are not errors, and neither arm flags them. Counted against all 142 plants, arm B's recall is 118/142 (83.1%); the miss is the tolerance, not the recomputation.
- Both arms flag all 21 recall plants.
- Four further seeds (20261210 to 20261213, also in `robustness_output.txt`) give the same picture: arm B flags every out-of-tolerance plant and no clean task, and arm A catches no compose error.

These ratios hold for this generator's error kinds; a composition error the generator does not plant (for example, a wrong operator that happens to give the right number) is not measured.

## Why new

#170 (`mb-answer-vs-witness`) asks whether a right answer comes with an admissible witness, so its stronger arm checks evidence; here the reader's evidence is complete (every required card is cited) and the answer is still wrong, so arm B recomputes from that evidence instead of checking a certificate. #177 (`w41-local-guarantee-is-not-composed`) composes local cost guarantees into one fixed sum against a shared cap, with no recall arm; here the composition is declared per task (`sum`, `product` or `bridge`), recall and composition are scored as two separate verdicts, and a recall control shows both arms agreeing when recall fails. #179 (`w42-numerically-correct-is-not-justified-precision`) passes a numerically right value and fails it on reported precision; here the value itself is wrong and the tolerance is declared in `tasks.json`, and precision is not judged. The claim stays in this toy, with these fixtures; there is no claim about any model.

## Exits

| command | result | exit |
|---|---|---|
| `check.py TASKS CARDS READER [--arm A\|B]` | every verdict `OK` | 0 |
| `check.py TASKS CARDS READER [--arm A\|B]` | any `ESCALATE` or `HOLD` | 1 |
| `check.py ... --expect EXPECTED` | every verdict equals the declared one (`result=MATCH`) | 0 |
| `check.py ... --expect EXPECTED` | any differs (`MISMATCH` lines, `result=MISMATCH`) | 1 |
| any | malformed input: empty stdout, exactly one stderr line `DENY <code>: <detail>` | 2 |

DENY codes: `missing_input`, `bad_json` (not JSON, not UTF-8, a duplicate object key, NaN), `oversized` (over 65536 bytes), `unknown_key`, `missing_key`, `bad_type` (including a boolean or string answer), `bad_value`, `task_file_mismatch`, `unknown_card`, `duplicate_id`, `task_coverage` (an output for an unknown task, a task with no output or two), `bad_bridge`, and `timeout`. `TIMEOUT={"seconds":60,"on_expiry":"DENY"}`; DENY is the only `on_expiry` value. The 34 fixtures cover the first 12 codes; `timeout` is covered by a test.

## How to run (from this folder)

```
python3 -B check.py tasks.json cards reader_outputs.json --arm A
python3 -B check.py tasks.json cards reader_outputs.json --arm B --expect expected.json
python3 -B robustness.py | cmp - robustness_output.txt
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-09/w48-recall-is-not-composition/run_tests.sh` runs everything and exits 0.

## Limits

- Synthetic only: invented workers, keys, units and numbers; not the paper's models, documents, encoders or benchmark.
- No latent or KV-cache mechanism, and no figure or number from the paper; its reported counts are the authors' and were not re-run.
- The reader outputs are authored, not produced by any agent; there is no claim about any model or any real handoff.
- Arm B can only catch what the declared tolerance makes an error, and only for the three operators declared here.
- One verdict per task from one rule; no voting or aggregation across readers or judges.
