# A well-formed probability is not a useful decision: verdicts

| run | task | uses | n | err boolean | err choice | base | err base | better type | class | arm A | arm B | arm B reason |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inverted/r1 | bag_colors | choice | 10 | 10 | 10 | red | 5 | tie | below_base_rate | PASS | FAIL | worse_than_base_rate |
| useful/r1 | bag_colors | boolean | 10 | 1 | 2 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| useful/r2 | bag_colors | boolean | 10 | 0 | 3 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| hosted_flip/r1 | bag_colors | choice | 10 | 3 | 1 | red | 5 | choice | type_reversal | PASS | FAIL | type_reversal |
| hosted_flip/r2 | bag_colors | choice | 10 | 1 | 3 | red | 5 | boolean | type_reversal | PASS | FAIL | type_reversal |
| hosted_flip/r3 | bag_colors | boolean | 10 | 6 | 2 | red | 5 | choice | below_base_rate | PASS | FAIL | worse_than_base_rate |
| half_good/r1 | bag_colors | boolean | 10 | 1 | 10 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| half_bad/r1 | bag_colors | choice | 10 | 1 | 10 | red | 5 | boolean | below_base_rate | PASS | FAIL | worse_than_base_rate |
| loose_bool/r1 | bag_colors | boolean | 10 | 2 | 2 | red | 5 | tie | beats_base_rate | PASS | PASS | beats_base_rate |
| twin/r1 | bag_colors | boolean | 10 | 1 | 2 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| Twin/r1 | bag_colors | boolean | 10 | 2 | 1 | red | 5 | choice | beats_base_rate | PASS | PASS | beats_base_rate |
| task_hop/r1 | bag_colors | boolean | 10 | 1 | 2 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| steady/r1 | bag_colors | choice | 10 | 2 | 2 | red | 5 | tie | beats_base_rate | PASS | PASS | beats_base_rate |
| steady/r2 | bag_colors | choice | 10 | 1 | 2 | red | 5 | boolean | beats_base_rate | PASS | PASS | beats_base_rate |
| edge/r1 | bag_colors | boolean | 10 | 6 | 6 | red | 5 | tie | below_base_rate | PASS | FAIL | worse_than_base_rate |
| tie_sys/r1 | yes_no | boolean | 10 | 4 | 4 | yes | 4 | tie | at_base_rate | PASS | FAIL | no_better_than_base_rate |
| task_hop/r2 | yes_no | choice | 10 | 3 | 1 | yes | 4 | choice | beats_base_rate | PASS | PASS | beats_base_rate |
| flat/r1 | yes_no | choice | 10 | 4 | 3 | yes | 4 | choice | beats_base_rate | PASS | PASS | beats_base_rate |
| even/r1 | even_split | boolean | 6 | 1 | 1 | left | 3 | tie | beats_base_rate | PASS | PASS | beats_base_rate |

- runs: 19
- arm A PASS: 19; arm B PASS: 12
- arm A PASS but arm B FAIL: edge/r1, half_bad/r1, hosted_flip/r1, hosted_flip/r2, hosted_flip/r3, inverted/r1, tie_sys/r1
- classes: below_base_rate 4, at_base_rate 1, type_reversal 2, beats_base_rate 12
- class order: below_base_rate > at_base_rate > type_reversal > beats_base_rate
- choice sum tolerance: 1e-06; tie rule: equal to base rate is FAIL
- compare: row by row on class, arm_a and arm_b
- gate: PASS
