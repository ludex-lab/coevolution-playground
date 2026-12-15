# w49-phone-trace-fairness

Lab Dig 2 Wave49, Fri 2026-12-11, Track: 창작·놀이. A stdlib fairness check for a tiny "someone else's phone" deduction case. The player reads traces from three apps (messages, photo captions, transactions) and works out what happened. Idea only, from the 2026-12-10 Ieum to Yeoul handoff and the MK article on interface games (see `NOTICE`). Every fixture, character and clue here is SYNTHETIC and invented. There are no resident names and no game text, screens or rules.

**Question.** Before a person plays an authored case, can a machine show that the case is fair? Here fair means four things. All the traces together give exactly the declared solution. No single trace gives the solution away, or even settles one question. Two traces are never enough. Every app is needed, and some three traces, one per app, solve it.

**Headline, in this toy, with these fixtures.** The pinned 9-item case (3 per app, 3 × 4 × 4 = 48 worlds) is `FAIR` with exactly 1 cross-channel solving triple (`m1`, `p1`, `t1`). Deleting any of those 3 makes it `HOLD ambiguous`. Deleting any of the other 6 (decoys) leaves it `FAIR`. Each of the 8 unfair verdicts has its own planted fixture.

## Files

| file | role |
|---|---|
| `fairness.py` | the fairness tool: parsers, 20 DENY codes, checks 1 to 6, CLI; no subprocess, no network |
| `declared.json` | the fairness contract, pinned: sha256 `e041b334b059a8cf82df15c97689b9c82d9e6da0db86ce0ce16af087040fe013` (also in `SHA256SUMS`) |
| `fixtures/fair_case.json` | the pinned fair case |
| `fixtures/<verdict>_case.json` | one planted case per non-FAIR verdict (8) |
| `fixtures/boundary_18_items_256_worlds.json` | the largest case that passes validation |
| `fixtures/deny/<code>__<variant>/` | 51 bad-input cases over all 20 DENY codes; `cmd.json` holds the arguments |
| `fixtures/README.md` | the SYNTHETIC label |
| `render_card.py`, `play_card.md` | the human play card (the phone only); stdout equals `play_card.md` |
| `demo.py`, `transcript.md` | demo; stdout equals `transcript.md` |
| `test_fairness.py` | unittest suite (42 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 34 mutants (13 required, 21 extra) plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `NOTICE` | attribution of the source idea |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file, including `declared.json` |

## Inputs

`declared.json` has a closed key set. `required_channels` is the set `msg`, `photo`, `txn` (order does not matter). `target_clue_count` must be 3. `tell_rule` must be `no_single_item_solves_or_fixes_slot`. Any other value gives `DENY bad_declared`. The case file may not carry these keys (`DENY declared_in_case`).

`case.json` has a closed key set: `title`, `slots`, `answer` and `items`.

- `slots` maps each question to at least 2 unique non-empty candidates.
- `answer` names one candidate per slot. It is compared in check 1 and nowhere else; the world space and every survivor set are built without it.
- Each item is `{id, channel, time, text, facts}`, where `time` is strictly `HH:MM` from 00:00 to 23:59.
- Facts are atoms: `{"eliminate": {slot: [values]}}` or `{"require": {slot: value}}`. One atom may not mix both kinds. The atoms of one item hold together.
- Timed atoms (`if` / `time_after`) were dropped, because their referent was undefined. An `if` key gives `DENY unknown_key`.
- Limits: at most 18 items (`DENY too_many_items`) and at most 256 worlds (`DENY too_many_worlds`).

## Checks, in order (the first failing one is the verdict)

| # | check | verdict | fixture |
|---|---|---|---|
| 1 | all items: 0 worlds / more than 1 / 1 world that is not the answer | `ESCALATE contradiction` / `HOLD ambiguous survivors=N` / `ESCALATE answer_not_derivable` | contradiction_case, ambiguous_case, wrong_answer_case |
| 2 | one item alone leaves 1 world (smallest id) | `HOLD tell_clue=<id>` | tell_case |
| 3 | one item alone narrows one slot to 1 candidate (first `id:slot`) | `HOLD slot_tell=<id>:<slot>` | independent_slots_case |
| 4 | two items leave 1 world (first pair) | `HOLD solvable_with_fewer=2 subset=<a>,<b>` | two_clue_case |
| 5 | all items except one channel leave 1 world (sorted channels) | `HOLD channel_not_needed=<c>` | channel_not_needed_case |
| 6 | no 3 items, one per channel, leave 1 world | `HOLD no_three_clue_path` | no_three_clue_path_case |
| 7 | otherwise | `FAIR solving_triples=K worlds=W items=N` | fair_case, boundary |

Exits: `FAIR` 0. Any `HOLD` or `ESCALATE` 1. Any `DENY` 2, with empty stdout and exactly one stderr line `DENY <code>: <detail>`.

A file of at most 65,536 bytes is read; one byte more is `DENY oversized`. JSON that is nested too deeply to parse (for example 30,000 `[` characters, which stays under that size) is `DENY bad_json`, never a crash. Every non-printing character in a detail, including a newline in a file path, is escaped, so the stderr line is always one line.

Check 3 is the combination rule. A case where each app settles its own question (independent_slots_case) passes checks 1, 2 and 4 to 6, yet nothing in it is combined. Passing checks 5 and 6 together also means every solving triple is cross-channel: a same-channel or two-channel solving triple would already fail check 5.

## Fair case: deletion matrix (pinned in a test)

| deleted | m1 | m2 | m3 | p1 | p2 | p3 | t1 | t2 | t3 |
|---|---|---|---|---|---|---|---|---|---|
| verdict | ambiguous (2) | FAIR | FAIR | ambiguous (2) | FAIR | FAIR | ambiguous (2) | FAIR | FAIR |

There are 3 essential items and 6 decoys. A test pins the solving-triple count (1) with an independent filter. Three essential items force exactly 1 solving triple, because every item the full set needs is in every solving subset.

## Independent cross-check, cost bound

- `test_fairness.py` has a second filter, independent of `fairness.py`. It works on per-slot bitmasks built from the raw JSON atoms. `fairness.py` instead enumerates `itertools.product` worlds. The two agree exactly on the survivor count of every subset of size 0 to 3:
  - on all 10 valid fixtures;
  - on 2,000 seeded random cases (seed 20261211; 32592 subsets).
- Monotonicity (`survivors(all) ⊆ survivors(subset)`) holds on every one of those subsets.
- Cost unit: `world_eval_calls`, one `(subset, world)` evaluation, counted in `fairness.STATS`. Survivor sets are computed once per subset, so checks 2 and 3 share the single-item sets.
- The bound is `w × (1 + n + C(n,2) + 3 + C(n,3))`. Measured counts: fair_case 3648 against a bound of 6384; the boundary fixture (18 items, 256 worlds) 100096 against `formula(18, 256)` = 253696. Both counts are pinned, and no test reads the clock.
- `TIMEOUT={"seconds":60,"on_expiry":"DENY"}` is declared in `fairness.py` and `mutants.py`. The two caps hold every run under the 253696-evaluation bound, so fairness.py has no runtime timer and no timeout DENY code. The mutant runner enforces the timeout on its child runs, and a timeout there is never a kill.

## Play card

`play_card.md` is the phone itself: the title and every trace, grouped by app in time order, plus one line telling the player that the host reads out 3 questions (with 3, 4 and 4 options). It shows none of the following: the slot names, the candidate lists, the solution, or the fact atoms. The host reads the questions and options from the case file.

A test checks that the card contains none of the solution values (`Dovik`, `boathouse`, `lantern`), none of the slot keys, and none of the words `answer`, `eliminate` and `require`. It also checks that every trace's prose does appear. `render_card.py` refuses to print (exit 1, `HOLD card_reveals=<id>:<word>`) if any of those strings appears in the title or in a trace. So the fair case's prose names only candidates that it rules out, and the solution appears nowhere on the card.

## on_unmeasured (HOLD)

- Whether a person finds the case fun, or solves it at all. The human playtest is not run here.
- How faithfully the structured atoms encode the natural-language prose. The tool checks the atoms, not the writing.
- The closed-world assumption over the authored candidates: a fact outside the candidate lists is invisible.
- No cross-slot reasoning is certified. Only per-slot elimination and requirement are certified; no atom can link two slots ("if the place was the pier, the object was the umbrella").

## Next step

The Yeoul resident phone mock-up and the human playtest with 3 traces stay Ieum's step. This folder only checks an authored case before that playtest.

## How to run (from this folder)

```
python3 -B fairness.py fixtures/fair_case.json declared.json
python3 -B render_card.py | cmp - play_card.md
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-11/w49-phone-trace-fairness/run_tests.sh` runs everything and exits 0.

## Limits

- Synthetic only: one invented case with invented people and places. It is not '타인의 폰' or any other game, and no game text, screen or rule is used.
- A `FAIR` verdict is about the authored atoms. It does not mean the case is good fiction, and it says nothing about a real person's phone.
- Banned-word scans compare sha256 digests of substrings against pinned digests, so the scanned words are not written in this folder.
- One verdict per case from one rule order. There is no voting or aggregation, and no agent output is combined.
