# fixtures (SYNTHETIC)

Every case here is invented: invented people (Ansel, Brin, Corra, Dovik), places, objects and traces, plus abstract slots (`q_a`, `a1` ...) in the small planted cases. No resident name, no game text.

- `fair_case.json`: the pinned fair case (9 items, 3 per app, 48 worlds).
- `contradiction_case.json`, `ambiguous_case.json`, `wrong_answer_case.json`, `tell_case.json`, `independent_slots_case.json`, `two_clue_case.json`, `channel_not_needed_case.json`, `no_three_clue_path_case.json`: one planted case per non-FAIR verdict.
- `boundary_18_items_256_worlds.json`: 18 items and 256 worlds, the largest case that passes validation.
- `deny/<code>__<variant>/`: 51 malformed-input cases over the 20 DENY codes, including 19 items, 257 worlds and JSON nested 30000 deep. `cmd.json` holds the arguments relative to the case folder.
