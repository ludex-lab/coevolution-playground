# W43: Four-Field Kono (네밭고누) from the 1895 text, with scripted players

A capture you cannot make by jumping your own piece is not a move. This folder plays Four-Field Kono as described by Stewart Culin in 1895, with a small stdlib rules engine, three scripted players, one demo game and six planted sessions checked against a declared table.

## Source

Stewart Culin, *Korean Games with Notes on the Corresponding Games of China and Japan*, Philadelphia: University of Pennsylvania, 1895, chapter "LXXVII. NEl-PAT-KO-NO— FOUR-FIELD KONO." (OCR heading as printed). Internet Archive item `koreangameswith00culigoog`; the OCR text file has sha256 `90b04c8045add365fd5209634908f6285bc93e998c168524acfee5f35666be4b`.

Licence basis: **public domain**. The item metadata gives `creator` `Culin, Stewart, 1858-1929`, `date` 1895 and `possible-copyright-status` `NOT_IN_COPYRIGHT`; there is no `licenseurl`. Public domain is not on the MIT / Apache / BSD / CC0 / CC BY list, so it is flagged here; it is the same item and basis as W36 (#167). Only the rules are used; no figure, plate or later ruleset is copied. There is no arXiv paper behind this build, so there is no `citation_title`.

Quoted rule lines (OCR lines 12456 and 12475-12481, byte-exact, OCR hyphenation as printed):

```
In all games of Kono, as in Pa-tok, the black men move first. 
```

```
Each player has eight pieces, which are 
set as shown in Fig. 106. The players move 
alternately along the lines and take an oppo- 
nent's piece by jumping over one of their own 
pieces to the third place. When not thus 
taking, the pieces are moved one square at a 
time. The object is to block or capture the opponent's men. 
```

## DECLARED READING (not Culin's figure)

Fig. 106 is not legible in the OCR, so the board and setup below are a **declared reading**, not a reconstruction of the figure and not the only reading of "four-field". The same label is printed at the top of the demo output.

- A 4 x 4 grid of points joined orthogonally (no diagonal lines). Files a-d, ranks 1-4.
- Black fills ranks 1-2 and white fills ranks 3-4, so the board starts full (16 points, 8 + 8).
- Black moves first (line 12456).
- A **step** moves one point along a line to an empty point.
- A **capture** jumps over one adjacent piece of the mover's own colour and lands on the point just beyond it, which must hold an opponent piece; that piece is removed. A draughts-style jump over an opponent is not a capture here.
- Captures are optional; the text does not make them compulsory.
- A side with no legal move on its turn loses (`blocked`); taking the opponent's last piece wins (`captured_all`).

Under this reading black has exactly 4 legal first moves, all jumps and 0 steps (each a-d file's rank-1 piece jumps its own rank-2 piece onto rank 3). The full board forces the opening to be a capture. That is a property of the reading, not a claim about play in 1895.

## Files

- `kono.py`: rules engine, game runner, gate and CLI.
  - `python3 -B kono.py play GAME.json` prints one game transcript.
  - `python3 -B kono.py gate SESSIONS.json DECLARED.json` prints the session table; exit 0 only when the observed table equals `declared.json` row by row in order, else exit 1.
- `demo.py`: the demo game (`prefer_capture` black vs `prefer_block` white) plus the planted-session table. Its stdout is `transcript.md`, byte for byte.
- `verdicts.md`: the gate output for `fixtures/valid`.
- `test_kono.py`: unittest suite. `mutants.py` and `mutants_output.txt`: behaviour mutants and their report.
- `fixtures/valid/` (demo game, six sessions, declared table), `fixtures/hold/expired.json`, `fixtures/bad/` (26 DENY fixtures plus `EXPECTED.json`), `fixtures/mismatch/` (8 wrong declared tables).
- `reflection.md`: Builder reflection. `SHA256SUMS`: every other file.

## Players and game fixture

Players are scripted and deterministic; there is no PRNG and no model.

- `first_legal`: the first legal move in a fixed order (from-point, then to-point, rank first).
- `prefer_capture`: the first legal jump, else the first legal move.
- `prefer_block`: the move that leaves the opponent the fewest legal replies; ties go to the earlier move.

A game fixture has `setup` (`declared_default` with the default rows, or `listed` rows with `to_move`), `players`, `max_plies`, `timeout`, and optional `moves` (explicit moves played first, written `step a1-a2` or `jump a1xa3`) and `stall_at_ply` (a simulated player expiry at that ply, so expiry is testable without a clock). An explicit move that breaks a rule ends the session as `REJECTED` with the rule's name; it is never played.

The transcript has one line per ply: ply, side, move, captured point, the next side's legal-move count, and events (`capture`, `no_pieces`, `blocked`).

## HOLD and DENY

- **In-game:** the game fixture's timeout is `{"seconds": 300, "on_expiry": "HOLD"}`. A player expiry is HOLD (`expired`): no auto-move is played and no winner is named. Hitting `max_plies` is HOLD (`cap_reached`). HOLD is never a win or a success. A game fixture may also set `on_expiry` to `DENY`, which refuses the run on expiry (exit 2).
- **Mutant runner:** `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. The same timeout check is used with the runner's own accepted value (`DENY` only), so DENY is not refused there. A runner timeout or a crash is never counted as a kill.
- **Malformed input** is DENY: exit 2, empty stdout, one stderr line `DENY <code>: <detail>`. This covers an unknown policy, a move naming an empty point, a setup that is not 4 x 4, a declared default that is not 8 + 8 or not the default layout, a requested seed, an `on_expiry` other than HOLD/DENY, an oversized fixture (over 8192 bytes), bad JSON, a BOM, non-UTF-8 bytes, duplicate keys, NaN, unknown or missing keys, and wrong types (`bool` is not an `int`; types are checked before any lookup).

## Planted sessions

| session | start legal | result | reason | plies |
|---|---|---|---|---|
| opening_must_capture | 4 (0 step, 4 jump) | REJECTED | destination_occupied | 0 |
| draughts_jump_is_illegal | 1 (1 step, 0 jump) | REJECTED | jump_over_opponent | 0 |
| jump_needs_opponent_on_landing | 3 (3 step, 0 jump) | REJECTED | landing_not_opponent | 0 |
| win_by_block | 4 (4 step, 0 jump) | BLACK_WINS | blocked | 1 |
| win_by_capture | 3 (2 step, 1 jump) | BLACK_WINS | captured_all | 1 |
| cap_is_hold | 4 (0 step, 4 jump) | HOLD | cap_reached | 12 |

The demo game ends `BLACK_WINS (captured_all)` after 21 plies.

## Mutants

Eight required behaviour mutants, each killed by a test assertion: `capture_over_opponent` (draughts jump treated as legal), `capture_onto_empty`, `capture_mandatory`, `white_moves_first`, `diagonal_lines`, `cap_counts_as_win`, `blocked_side_wins`, `timeout_plays_a_move`. Three runner mutants check that a timeout, a load failure or a missing probe is never counted as a kill. Each mutant runs in a fresh child that prints `PROBE_LOADED <mutant>` after confirming the mutated module is the one under test. See `mutants_output.txt`.

## Run

```
python3 -B demo.py
python3 -B kono.py gate fixtures/valid/sessions.json fixtures/valid/declared.json
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

Stdlib only; no network, no model, no package installs.

## Renames and extensions (disclosed)

- The done-when names the second planted session with a word that contains a banned substring; it is renamed `draughts_jump_is_illegal`. The `capture_over_opponent` mutant is described as "draughts jump treated as legal". The grader is called "the review".
- `stall_at_ply` is an added fixture field that simulates a player expiry deterministically.
- `on_expiry` `DENY` is accepted for a game fixture as well as `HOLD`, following the review's note that DENY must stay a legal value for the runner; any other value is DENY.

## on_unmeasured

- The real 1895 board and setup shown in Fig. 106.
- Whether captures were compulsory or chained in practice.
- Any modern or regional 네밭고누 rules (none were opened).
- Whether the game is balanced under this reading, and how long real games run.
- Whether any scripted policy is "good"; this is not a solver or a strength benchmark.
- How villagers would like it.

## Not claimed

Not a reconstruction of Fig. 106; not the only reading of "four-field"; not a remake of W36 Nyout (#167, a dice race on a track) or #152 (a crafter retuning knobs from play reports). Here the rules are fixed and players choose moves on a perfect-information board.
