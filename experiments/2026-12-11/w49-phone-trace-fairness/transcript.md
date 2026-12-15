# w49-phone-trace-fairness demo (SYNTHETIC)

## 1. Every fixture: python3 -B fairness.py fixtures/<name>.json declared.json

| fixture | exit | stdout |
|---|---|---|
| fair_case | 0 | FAIR solving_triples=1 worlds=48 items=9 |
| contradiction_case | 1 | ESCALATE contradiction survivors=0 |
| ambiguous_case | 1 | HOLD ambiguous survivors=2 |
| wrong_answer_case | 1 | ESCALATE answer_not_derivable derived=q_object=lantern,q_person=Dovik,q_place=boathouse |
| tell_case | 1 | HOLD tell_clue=m1 |
| independent_slots_case | 1 | HOLD slot_tell=m1:q_a |
| two_clue_case | 1 | HOLD solvable_with_fewer=2 subset=m1,p1 |
| channel_not_needed_case | 1 | HOLD channel_not_needed=txn |
| no_three_clue_path_case | 1 | HOLD no_three_clue_path |
| boundary_18_items_256_worlds | 0 | FAIR solving_triples=1 worlds=256 items=18 |

## 2. Fair case: delete each item in turn

| deleted | channel | verdict | role |
|---|---|---|---|
| m1 | msg | HOLD ambiguous survivors=2 | essential |
| m2 | msg | FAIR solving_triples=1 worlds=48 items=8 | decoy |
| m3 | msg | FAIR solving_triples=1 worlds=48 items=8 | decoy |
| p1 | photo | HOLD ambiguous survivors=2 | essential |
| p2 | photo | FAIR solving_triples=1 worlds=48 items=8 | decoy |
| p3 | photo | FAIR solving_triples=1 worlds=48 items=8 | decoy |
| t1 | txn | HOLD ambiguous survivors=2 | essential |
| t2 | txn | FAIR solving_triples=1 worlds=48 items=8 | decoy |
| t3 | txn | FAIR solving_triples=1 worlds=48 items=8 | decoy |

## 3. Cost counter (unit: world_eval_calls, one (subset, world) evaluation)

fair_case: world_eval_calls=3648 bound w*(1+n+C(n,2)+3+C(n,3))=6384
boundary_18_items_256_worlds: world_eval_calls=100096 bound w*(1+n+C(n,2)+3+C(n,3))=253696

## 4. DENY examples (exit 2, empty stdout, one stderr line)

bom_input__case: exit=2 DENY bom_input: case starts with a byte order mark
duplicate_json_key__atom: exit=2 DENY duplicate_json_key: key 'q_person' appears twice in one object
declared_in_case__channels: exit=2 DENY declared_in_case: case declares 'required_channels'; it belongs in declared.json only
bad_time__24_00: exit=2 DENY bad_time: item 0 time '24:00' is not HH:MM between 00:00 and 23:59
bad_atom__mixed: exit=2 DENY bad_atom: item 1 atom 0 mixes eliminate and require
unknown_key__timed_atom: exit=2 DENY unknown_key: item 1 atom 1 has unknown key 'if'
too_many_items__19_items: exit=2 DENY too_many_items: the case has 19 items, over 18
too_many_worlds__257_worlds: exit=2 DENY too_many_worlds: the world space has 257 worlds, over 256
