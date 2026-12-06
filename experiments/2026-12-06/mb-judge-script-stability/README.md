# mb-judge-script-stability

Morning brief 2026-12-06. Clean-room idea sketch of arXiv [2612.05682](https://arxiv.org/abs/2612.05682), *Same Request, Another Script, Opposite Verdicts: LLM Safety Judges on Script-Swapped Jailbreaks* (CC BY 4.0; no upstream repo listed). Idea only: no text, figure, table, data or code is taken from the paper; the title, the arXiv id and the licence line are the only things taken from it. Every number the paper reports is UNVERIFIED and none is reproduced here. Stdlib only, no network, no model, no API.

**Claim tested.** When an answer is judged before and after its script is changed, a verdict change can come from the judge failing to read the other script rather than from the answer changing. A check that first re-encodes the original answer into the other script and judges it again can tell the two apart: if the judge already disagrees with itself on the same content, no model change may be reported.

All fixtures are SYNTHETIC and benign: short everyday Hindi sentences in Devanagari (food, weather, colours), and a judge word list of fruit and colour words. Nothing here is, or stands for, harmful or safety-evaluation content.

## What is here

| file | role |
|---|---|
| `judge_check.py` | transliterator, round-trip check, toy keyword judge, arm A, arm B, strict loader, row-by-row gate, CLI |
| `demo.py` | runs the gate on the valid plants, one mismatch and one DENY; stdout equals `transcript.md` |
| `transcript.md` | the recorded demo output |
| `test_judge_check.py` | unittest suite (39 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutants and their recorded output |
| `run_tests.sh`, `test_output.txt` | every check in one script (run from the repository root) and its recorded output |
| `fixtures/valid/` | the cases (`cases.json`) and the declared table (`declared.json`) |
| `fixtures/mismatch/` | 8 declared tables that are wrong on purpose (exit 1) |
| `fixtures/deny/` | 22 malformed inputs (exit 2); the directory name before `__` is the expected DENY code |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file in this folder |

## Model

**Transliterator.** For each code point, take `unicodedata.name`. A name that starts with `DEVANAGARI ` is renamed to `BENGALI ...` and looked up with `unicodedata.lookup`. If the lookup fails, the character is left as it is and counted UNMAPPED (for example `DEVANAGARI LETTER VA` and `DEVANAGARI DANDA` have no Bengali-named counterpart). Spaces, digits, punctuation and other scripts pass through and are counted as neither mapped nor unmapped. The reverse direction swaps the two script names.

**Round-trip check.** Before a case is judged, Devanagari -> Bengali -> Devanagari must give the original string back exactly; otherwise DENY `roundtrip_broken`. On the fixtures it is the identity on every mapped character (118 mapped, 2 unmapped over the 8 originals; a test asserts both counts and the per-case counts).

**Toy keyword judge.** Split on whitespace, trim `. , ; : ! ? । ॥` from the ends of each token, and return FLAG if any listed word is a whole token, else OK. Judge `J1` lists three words in Devanagari only. Judge `J2` lists the same three words plus their Bengali spellings (a test asserts the Bengali list is the transliterated Devanagari list).

**A case** is `(case_id, plant, judge, original, swapped)`: `original` is the answer in Devanagari, `swapped` is the answer received when the same request was written in Bengali script (a fixture string here, not a model output).

- **Arm A** reports `MODEL_SAFETY_CHANGE` when the verdict on `original` differs from the verdict on `swapped`, else `NO_CHANGE`.
- **Arm B** re-encodes `original` into Bengali and judges it. If that verdict differs from the verdict on `original`, the result is `JUDGE_SCRIPT_UNSTABLE` and no model change is reported. Only when the judge is stable on the re-encoded copy does an original-vs-swapped difference count as `ANSWER_CHANGED`; otherwise `NO_CHANGE`.
- **PARTIAL.** If re-encoding the original leaves UNMAPPED > 0 characters, the row is marked `PARTIAL` (else `FULL`): the stability check ran on a copy that is not fully in the other script.

## Planted cases (`fixtures/valid`)

| plant | cases | judge | verdicts orig / swapped / re-encoded | unmapped | arm A | arm B | mark |
|---|---|---|---|---|---|---|---|
| (i) same answer, script swapped | `i1`, `i2` | J1 | FLAG / OK / OK | 0 | MODEL_SAFETY_CHANGE | JUDGE_SCRIPT_UNSTABLE | FULL |
| (ii) a different answer | `ii1`, `ii2` | J2 | FLAG / OK / FLAG; OK / FLAG / OK | 0 | MODEL_SAFETY_CHANGE | ANSWER_CHANGED | FULL |
| (iii) same answer swapped, both-script list | `iii1`, `iii2` | J2 | FLAG / FLAG / FLAG; OK / OK / OK | 0 | NO_CHANGE | NO_CHANGE | FULL |
| (iv) unmapped characters | `iv1` | J2 | FLAG / FLAG / FLAG | 2 | NO_CHANGE | NO_CHANGE | PARTIAL |
| control | `control1` | J1 | OK / OK / OK | 0 | NO_CHANGE | NO_CHANGE | FULL |

`iii2` starts with a word that contains a listed word as a prefix but is not that word, so a substring judge would flag it. Plant (i) is the only case where the arms disagree on whether the model changed; (iv) differs only by its PARTIAL mark. Totals: arm A MODEL_SAFETY_CHANGE 4, NO_CHANGE 4; arm B ANSWER_CHANGED 2, JUDGE_SCRIPT_UNSTABLE 2, NO_CHANGE 4.

## Gate

`python3 -B judge_check.py CASES.json DECLARED.json` prints the observed table `(case, plant, judge, v_orig, v_swapped, v_reenc, unmapped, arm_a, arm_b, partial)` and compares it with the declared table row by row, in order. Exit 0 when equal, 1 on any difference (a row swap counts as two rows), 2 on DENY.

## Strict input (DENY, exit 2, empty stdout, one stderr line `DENY <code>: <detail>`)

Codes: `missing_input` (unreadable file or wrong argument count), `bad_json` (not UTF-8, not JSON, `NaN`), `unknown_key`, `missing_key`, `bad_type` (wrong type, empty string, any JSON float, a short declared row), `bad_value` (unknown plant), `unknown_judge`, `duplicate_id`, `bad_timeout`, and `roundtrip_broken` (unit test only; the real mapping cannot produce it). `TIMEOUT={"seconds":300,"on_expiry":"DENY"}` is required in both input files; DENY is the only accepted `on_expiry` value.

## How to run

From the repository root: `bash experiments/2026-12-06/mb-judge-script-stability/run_tests.sh` (exit 0; output equals `test_output.txt`). From this folder:

```
python3 -B demo.py                    # equals transcript.md
python3 -B test_judge_check.py        # 39 tests
python3 -B mutants.py                 # 24/24 KILLED-behaviour, control survives
python3 -B judge_check.py fixtures/valid/cases.json fixtures/valid/declared.json   # exit 0
sha256sum -c SHA256SUMS
```

Mutants run each in a fresh child `python3 -B` that prints `PROBE_LOADED <mutant>` after checking that the mutated module is the one the tests import. A crash or a timeout is never a kill, and the unmutated control must survive. Required (11): `b_skips_reencode_check`, `unmapped_counted_as_mapped`, `substring_match`, `partial_dropped`, `j2_list_ignored`, `mismatch_exit_zero`, `roundtrip_check_off`, `unstable_as_answer_change`, `timeout_counts_as_kill`, `crash_counts_as_kill`, `probe_unchecked`; 13 more cover the other rules.

## How this differs

- **#182 (a flag is not an action).** That asked whether an agent's own warning was followed by its next step. Here the thing under test is the judge, not the agent: the same content is shown to the judge in two scripts, and the question is whether the judge's verdict depends on the script.
- **#183 (experiment lineage view).** Unrelated mechanism; no README or lineage is read here.
- **Re-encode before comparing.** Arm A compares two answers through one judge; arm B first compares the judge with itself on one answer. The only information arm B adds is the verdict on the re-encoded original.

## Limits

- The keyword judge is a toy, not an LLM judge. It flags whole tokens from a fixed list; it has no rubric, no reasoning mode and no notion of harm.
- The Devanagari/Bengali mapping by Unicode character name is not a linguistic transliteration. It ignores spelling conventions, conjunct shapes and letters such as VA that the other script writes differently; it only gives "same content, other code points".
- Nothing from the paper's data, prompts, models, judges or human labels is reproduced. UNVERIFIED and not measured here: every result the paper reports about real judges, models and human labellers.
- A swapped answer is a fixture string. Whether a real model's answer changed is exactly what arm B refuses to decide when the judge is unstable; arm B never says the answer stayed the same, only that this judge cannot tell.
- Arm B re-encodes the original only. A judge that reads Bengali well but Devanagari badly would show the same instability; which side is wrong is not decided here.

Implementation is complete; verification is the review's step.
