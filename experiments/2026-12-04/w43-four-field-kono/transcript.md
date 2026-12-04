# Four-Field Kono (네밭고누): one scripted game

DECLARED READING: 4x4 orthogonal points; black fills ranks 1-2, white ranks 3-4; the board starts full (8 + 8); black moves first. Fig. 106 is not legible in the OCR, so this setup is a reading, not a reconstruction of the figure.

Source: Stewart Culin, Korean Games (1895), ch. LXXVII Four-Field Kono; Internet Archive item koreangameswith00culigoog, possible-copyright-status NOT_IN_COPYRIGHT.

players: black prefer_capture, white prefer_block; max_plies 40; timeout seconds=300 on_expiry=HOLD
start: black to move; legal 4 (0 step, 4 jump)

```
    a b c d
  4 w w w w
  3 w w w w
  2 b b b b
  1 b b b b
```

| ply | side | move | captured | next legal | events |
|---|---|---|---|---|---|
| 1 | black | jump a1xa3 | a3 | 4 | capture |
| 2 | white | jump c3xa3 | a3 | 5 | capture |
| 3 | black | jump b1xb3 | b3 | 4 | capture |
| 4 | white | step d3-c3 | - | 6 | - |
| 5 | black | jump c1xc3 | c3 | 2 | capture |
| 6 | white | jump a4xa2 | a2 | 9 | capture |
| 7 | black | jump b2xb4 | b4 | 5 | capture |
| 8 | white | step a3-a4 | - | 8 | - |
| 9 | black | jump c2xc4 | c4 | 5 | capture |
| 10 | white | step a2-a1 | - | 9 | - |
| 11 | black | jump b4xd4 | d4 | 4 | capture |
| 12 | white | step a4-b4 | - | 9 | - |
| 13 | black | jump d4xb4 | b4 | 2 | capture |
| 14 | white | step a1-b1 | - | 9 | - |
| 15 | black | step d1-c1 | - | 2 | - |
| 16 | white | step b1-a1 | - | 12 | - |
| 17 | black | step c1-b1 | - | 1 | - |
| 18 | white | step a1-a2 | - | 12 | - |
| 19 | black | step b1-a1 | - | 2 | - |
| 20 | white | step a2-b2 | - | 11 | - |
| 21 | black | jump b4xb2 | b2 | 0 | capture,no_pieces |

final board:

```
    a b c d
  4 . . b .
  3 . b b .
  2 . b . b
  1 b . . .
```

result: BLACK_WINS (captured_all) after 21 plies

## Planted sessions

| session | start legal | result | reason | plies |
|---|---|---|---|---|
| opening_must_capture | 4 (0 step, 4 jump) | REJECTED | destination_occupied | 0 |
| draughts_jump_is_illegal | 1 (1 step, 0 jump) | REJECTED | jump_over_opponent | 0 |
| jump_needs_opponent_on_landing | 3 (3 step, 0 jump) | REJECTED | landing_not_opponent | 0 |
| win_by_block | 4 (4 step, 0 jump) | BLACK_WINS | blocked | 1 |
| win_by_capture | 3 (2 step, 1 jump) | BLACK_WINS | captured_all | 1 |
| cap_is_hold | 4 (0 step, 4 jump) | HOLD | cap_reached | 12 |

rows 6; wins 2; HOLD 1 (never a win); REJECTED 3
declared table: match
