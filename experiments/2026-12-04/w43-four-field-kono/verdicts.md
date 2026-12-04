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
