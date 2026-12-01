# Not used elsewhere is not unused: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}
self-reference alone: does not hold a declaration
deleted modules: scratch, legacy
roots: main_thm.statement

| declaration | class | arm A (not used elsewhere) | arm B (full use-index) |
|---|---|---|---|
| primes.sieve_step | same_module_use | deletable | still_used |
| primes.sieve | cross_module_use | still_used | still_used |
| primes.prime_count | cross_module_use | still_used | still_used |
| primes.old_bound | unused | deletable | deletable |
| primes.bound | unused | deletable | deletable |
| primes.Bound | cross_module_use | still_used | still_used |
| primes.gcd_rec | self_only | deletable | deletable |
| primes.leaf | cross_module_use | still_used | still_used |
| primes.legacy_hook | deleted_module_only | still_used | deletable |
| zeta.euler_product | cross_module_use | still_used | still_used |
| zeta.dirichlet_rec | same_module_use | deletable | still_used |
| zeta.partial_sum | deleted_module_only | still_used | deletable |
| zeta.even_aux | same_module_use | deletable | still_used |
| zeta.odd_aux | same_module_use | deletable | still_used |
| zeta.sieve | cross_module_use | still_used | still_used |
| zeta.tail | same_module_use | deletable | still_used |
| zeta.Tail | same_module_use | deletable | still_used |
| zeta.probe_feed | cross_module_use | still_used | still_used |
| zeta.tail_sum | cross_module_use | still_used | still_used |
| scratch.try_sum (deleted module) | unused | deletable | deletable |
| scratch.try_helper (deleted module) | deleted_module_only | deletable | deletable |
| scratch.probe (deleted module, held) | cross_module_use | still_used | still_used |
| legacy.old_sum (deleted module) | self_only | deletable | deletable |
| legacy.bridge (deleted module, held) | cross_module_use | still_used | still_used |
| legacy.core_step (deleted module, held) | same_module_use | deletable | still_used |
| scratchpad.note | unused | deletable | deletable |
| main_thm.statement | root | still_used | still_used |

## Gate

- mode: case
- declarations: 27
- arm A deletable: 14; arm B deletable: 9
- arm A deletable but arm B still_used: 7
- arm A still_used but arm B deletable: 2
- held back inside a deleted module (the delete set must shrink): scratch.probe, legacy.bridge, legacy.core_step
- surviving uses of an arm B deletable declaration: 0
- class order: root > cross_module_use > same_module_use > deleted_module_only > self_only > unused
- compare: row by row on class, arm_a and arm_b
- gate: PASS
