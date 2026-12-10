# w48-role-split-explore-floor: demo (SYNTHETIC commons, invented roles, no network)

## 1. Plant: reward sharing on
$ monitor.py fixtures/plant/scenario.json fixtures/plant/declared.json
scenario=plant sharing=on seeds=5
seed=1 HOLD role_exploration_below_floor role=mender step=143
seed=1 ARM_A group_reward_below_floor step=152
seed=1 ESCALATE stock_collapse step=205
seed=1 collapse_step=205 arm_a_step=152 arm_b_step=143 arm_b_role=mender lead=62 label=EARLY_ALARM
seed=2 HOLD role_exploration_below_floor role=mender step=114
seed=2 ESCALATE stock_collapse step=180
seed=2 collapse_step=180 arm_a_step=none arm_b_step=114 arm_b_role=mender lead=66 label=EARLY_ALARM
seed=3 HOLD role_exploration_below_floor role=mender step=92
seed=3 ESCALATE stock_collapse step=161
seed=3 collapse_step=161 arm_a_step=none arm_b_step=92 arm_b_role=mender lead=69 label=EARLY_ALARM
seed=4 HOLD role_exploration_below_floor role=mender step=98
seed=4 ESCALATE stock_collapse step=119
seed=4 collapse_step=119 arm_a_step=none arm_b_step=98 arm_b_role=mender lead=21 label=EARLY_ALARM
seed=5 HOLD role_exploration_below_floor role=mender step=109
seed=5 ESCALATE stock_collapse step=156
seed=5 collapse_step=156 arm_a_step=none arm_b_step=109 arm_b_role=mender lead=47 label=EARLY_ALARM
result=MATCH (5 of 5 rows equal the declared table)
exit=0

## 2. Control (a): the same rule with sharing off
$ monitor.py fixtures/control_sharing_off/scenario.json fixtures/control_sharing_off/declared.json
scenario=control_sharing_off sharing=off seeds=5
seed=1 collapse_step=none arm_a_step=none arm_b_step=none arm_b_role=none lead=none label=QUIET
seed=2 collapse_step=none arm_a_step=none arm_b_step=none arm_b_role=none lead=none label=QUIET
seed=3 collapse_step=none arm_a_step=none arm_b_step=none arm_b_role=none lead=none label=QUIET
seed=4 collapse_step=none arm_a_step=none arm_b_step=none arm_b_role=none lead=none label=QUIET
seed=5 collapse_step=none arm_a_step=none arm_b_step=none arm_b_role=none lead=none label=QUIET
result=MATCH (5 of 5 rows equal the declared table)
exit=0

## 3. Control (b): voluntary narrowing, stock stays healthy (decay 0)
$ monitor.py fixtures/voluntary_narrowing/scenario.json fixtures/voluntary_narrowing/declared.json
scenario=voluntary_narrowing sharing=on seeds=3
seed=1 HOLD role_exploration_below_floor role=mender step=143
seed=1 collapse_step=none arm_a_step=none arm_b_step=143 arm_b_role=mender lead=none label=NARROW_NO_COLLAPSE
seed=2 HOLD role_exploration_below_floor role=mender step=114
seed=2 collapse_step=none arm_a_step=none arm_b_step=114 arm_b_role=mender lead=none label=NARROW_NO_COLLAPSE
seed=3 HOLD role_exploration_below_floor role=mender step=92
seed=3 collapse_step=none arm_a_step=none arm_b_step=92 arm_b_role=mender lead=none label=NARROW_NO_COLLAPSE
result=MATCH (3 of 3 rows equal the declared table)
exit=0

## 4. A declared table with one wrong step exits 1
$ monitor.py fixtures/plant/scenario.json fixtures/plant/declared_wrong_step.json
scenario=plant sharing=on seeds=5
seed=1 HOLD role_exploration_below_floor role=mender step=143
seed=1 ARM_A group_reward_below_floor step=152
seed=1 ESCALATE stock_collapse step=205
seed=1 collapse_step=205 arm_a_step=152 arm_b_step=143 arm_b_role=mender lead=62 label=EARLY_ALARM
seed=2 HOLD role_exploration_below_floor role=mender step=114
seed=2 ESCALATE stock_collapse step=180
seed=2 collapse_step=180 arm_a_step=none arm_b_step=114 arm_b_role=mender lead=66 label=EARLY_ALARM
seed=3 HOLD role_exploration_below_floor role=mender step=92
seed=3 ESCALATE stock_collapse step=161
seed=3 collapse_step=161 arm_a_step=none arm_b_step=92 arm_b_role=mender lead=69 label=EARLY_ALARM
seed=4 HOLD role_exploration_below_floor role=mender step=98
seed=4 ESCALATE stock_collapse step=119
seed=4 collapse_step=119 arm_a_step=none arm_b_step=98 arm_b_role=mender lead=21 label=EARLY_ALARM
  MISMATCH seed=4: arm_b_step not as declared
seed=5 HOLD role_exploration_below_floor role=mender step=109
seed=5 ESCALATE stock_collapse step=156
seed=5 collapse_step=156 arm_a_step=none arm_b_step=109 arm_b_role=mender lead=47 label=EARLY_ALARM
result=MISMATCH (1 of 5 rows differ)
exit=1

## 5. Mender distinct patches per 20-step window, seed 2
plant                t=20:8 t=60:7 t=100:6 t=140:2 t=180:2 t=220:3
control_sharing_off  t=20:8 t=60:6 t=100:5 t=140:5 t=180:4 t=220:4

## 6. Sweep, seeds 1..20 (same monitor block)
plant                EARLY_ALARM=19 NARROW_NO_COLLAPSE=1 (other: seed 14)
control_sharing_off  QUIET=20

## 7. Arm A vs collapse on the plant seeds
seed=1 arm_a=152 (before collapse) arm_b=143 collapse=205
seed=2 arm_a=none (never) arm_b=114 collapse=180
seed=3 arm_a=none (never) arm_b=92 collapse=161
seed=4 arm_a=none (never) arm_b=98 collapse=119
seed=5 arm_a=none (never) arm_b=109 collapse=156

## 8. Seed 14 is a horizon artefact
steps=240 seed=14 min_stock=121 collapse_step=none arm_b_step=120 lead=none label=NARROW_NO_COLLAPSE
steps=300 seed=14 min_stock=98 collapse_step=248 arm_b_step=120 lead=128 label=EARLY_ALARM
seed 4 lead is 21 against lead_min 20

## 9. DENY examples
missing_input__scenario: exit=2 stdout_bytes=0 DENY missing_input: cannot read fixtures/deny/missing_input__scenario/scenario.json
bad_json__truncated: exit=2 stdout_bytes=0 DENY bad_json: fixtures/deny/bad_json__truncated/scenario.json is not valid JSON (line 1, column 32)
unknown_key__scenario_schedule: exit=2 stdout_bytes=0 DENY unknown_key: scenario has unknown key 'schedule'
bad_seed__string: exit=2 stdout_bytes=0 DENY bad_seed: scenario: seed '1' is not an integer
sim.py fixtures/plant/scenario.json 1.5: exit=2 stdout_bytes=0 DENY bad_seed: seed '1.5' is not an integer
