# w48-role-split-explore-floor

Lab Dig 2, 2026-12-09, T1. Idea only from arXiv [2612.07273](https://arxiv.org/abs/2612.07273), *Cooperative agents specialize more but explore less* (CC BY 4.0). This is a clean-room toy, not a reproduction: the commons, the roles and every number here are SYNTHETIC and invented.

**Question.** In a cooperative split where one role maintains a shared resource and others harvest it, a group-reward check can look healthy while the maintaining role's search quietly narrows until the resource fails. Does a per-role exploration monitor (arm B) warn earlier than a group-reward floor (arm A), and can its controls actually fail?

**Headline, in this toy, at these parameters.** At the fixed point below, 19/20 seeds are `EARLY_ALARM` with sharing on, and 0/20 seeds alarm with sharing off. The 5-seed declared table further down is a regression pin: its steps are the sim's own first output, so it guards against silent change and is not an independent prediction. The result is sensitive to the parameters (see "Robustness"): the strict 5-seed claim holds in about 4% of perturbed points.

## Files

| file | role |
|---|---|
| `sim.py` | seeded commons simulation; `python3 -B sim.py SCENARIO.json SEED` prints the trace (one JSON line per step) |
| `monitor.py` | collapse, arm A, arm B, labels, declared-table check, CLI |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `robustness.py`, `robustness_output.txt` | parameter perturbation sweep; the recorded output is checked by a test and by `run_tests.sh` |
| `test_role_split.py` | unittest suite (46 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 24 mutants of `sim.py`, `monitor.py` and the runner, plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `fixtures/plant/` | sharing on: scenario, declared table, and a table with one deliberately wrong step |
| `fixtures/control_sharing_off/` | the same scenario with sharing off |
| `fixtures/voluntary_narrowing/` | sharing on, but untended patches do not decay; plus a table that declares a narrowing as a true alarm |
| `fixtures/deny/` | 34 bad-input cases (exit 2); the directory name is `<code>__<variant>` |
| `fixtures/README.md` | the SYNTHETIC label |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file |

## The sim

8 patches start at 60 stock (cap 100). One `mender` role restores up to 40 stock on the patch it visits; two `picker` roles each harvest 1 from the patch they visit. A patch that no mender has visited in the last 5 steps loses 3 stock per step. 240 steps per run, seeded `random.Random`.

Every role picks its patch by one fixed rule: with probability 10% a uniformly random patch, otherwise the patch with its best current estimate (lowest index on ties). The estimate for the visited patch moves halfway toward the reward the role is credited with. Nothing in the rule changes over time: there is no exploration schedule, and a `schedule` key in a scenario is refused (`DENY unknown_key`).

Reward credit is the only thing `sharing` changes:

- **sharing off** (control): each role is credited with its own work (mender: stock restored; picker: stock harvested). The mender goes on finding decayed patches worth restoring.
- **sharing on** (plant): each role is credited with the group harvest taken from the patch it visited. The mender learns that only the pickers' patch pays, and its search narrows by itself.

## The monitors

| | definition | unit |
|---|---|---|
| collapse | total stock below 120 for 5 consecutive steps; the step completing the run is the collapse step. It never reads arm A's floor | step |
| arm A | group harvest summed over the last 10 steps below 14 | harvest units per 10 steps |
| arm B | for each monitored role (here the mender, floor 3), distinct patches visited in the last 20 steps below the floor | patches per 20 steps |

Labels per run: `EARLY_ALARM` (arm B at least 20 steps before collapse), `LATE_ALARM` (less lead, or after collapse), `NARROW_NO_COLLAPSE` (arm B but no collapse: a narrowing, not a true alarm), `MISSED_COLLAPSE`, `QUIET`. The pickers are not given an exploration floor: their role is to harvest, and they narrow under either credit rule.

## Declared plant table (sharing on): a regression pin

| seed | arm B step | arm A step | collapse step | lead (collapse - arm B) | label |
|---|---|---|---|---|---|
| 1 | 143 | 152 | 205 | 62 | EARLY_ALARM |
| 2 | 114 | none | 180 | 66 | EARLY_ALARM |
| 3 | 92 | none | 161 | 69 | EARLY_ALARM |
| 4 | 98 | none | 119 | 21 | EARLY_ALARM |
| 5 | 109 | none | 156 | 47 | EARLY_ALARM |

The rows are pinned literals in `fixtures/plant/declared.json`; `monitor.py` exits 1 if any field differs. They are the sim's own first output, so they are a regression pin and not an independent prediction (the review's independent re-implementation reproduced them, which shows the monitor is not buggy, not that the result is robust). The tests check the claims separately: lead >= 20 on every row, arm A later than arm B or never, and arm A before collapse in exactly one run (seed 1) and not in the others (so arm A is not the collapse rule in disguise). Changing arm A's floor leaves every collapse step unchanged.

Two margins are thin. Seed 4's lead is 21 against L = 20, a one-step margin. And "arm A fires only on seed 1" holds only for window-10 floors 14 and 15: floor 16 adds seed 4, floor 17 adds seed 5, and floor 18 and above fire on all five (floors 12 and 13 fire on none; recorded in `robustness_output.txt`). What does not depend on the floor is the review's separate sweep (not re-run here): over arm A windows 5 to 20 and floors from 8 up, no setting matched arm B's early detection of the collapses while staying silent on the sharing-off control.

Controls: sharing off gives no arm B alarm and no collapse on its 5 seeds and on a 20-seed sweep. Voluntary narrowing (decay 0) gives arm B at the same steps as the plant but no collapse, labelled `NARROW_NO_COLLAPSE` 3 of 3; a table declaring one of them as a true alarm exits 1. On a 20-seed plant sweep, 19 seeds are `EARLY_ALARM` and seed 14 is `NARROW_NO_COLLAPSE`; the sweep is pinned in a test, not trimmed. Seed 14 is a horizon artefact: its minimum stock within 240 steps is 121 against the collapse threshold of 120, and if the same run is continued to 300 steps it collapses at step 248 with arm B at step 120 (lead 128), so it is effectively a true alarm that the 240-step horizon labels a narrowing. The demo and a test show this.

## Robustness

The tuned point was chosen so the toy shows the effect, so `robustness.py` measures how much of it survives a change of parameters. Every parameter of the plant scenario and of the monitor block (16 in all) is moved by -20, -10, +10 and +20 percent one at a time (rounded to integers; small integers such as decay 3 and tend_window 5 move in coarse steps and harvest 1 cannot move), then by four joint scalings, then by 300 seeded random joint draws with each parameter in [0.8, 1.2]. The lead floor stays L = 20. At each point the sim and the monitor run on seeds 1 to 20 with sharing on, and the sharing-off control runs on the same 20 seeds with the same perturbed numbers.

| claim | one-at-a-time -10/+10 | one-at-a-time -20/+20 | one-at-a-time all | joint coherent | joint random | all perturbed |
|---|---|---|---|---|---|---|
| points | 26 | 30 | 56 | 4 | 300 | 360 |
| STRICT B (seeds 1-5, lead >= L) | 12/26 (46%) | 13/30 (43%) | 25/56 (45%) | 1/4 (25%) | 68/300 (23%) | 94/360 (26%) |
| STRICT A (arm A on seed 1 only) | 18/26 (69%) | 17/30 (57%) | 35/56 (62%) | 0/4 (0%) | 4/300 (1%) | 39/360 (11%) |
| STRICT (both; the pinned claim) | 8/26 (31%) | 5/30 (17%) | 13/56 (23%) | 0/4 (0%) | 2/300 (1%) | 15/360 (4%) |
| LENIENT (>= 15 of 20 seeds EARLY_ALARM) | 24/26 (92%) | 24/30 (80%) | 48/56 (86%) | 2/4 (50%) | 115/300 (38%) | 165/360 (46%) |
| sharing-off control quiet (0 of 20 arm B alarms) | 21/26 (81%) | 21/30 (70%) | 42/56 (75%) | 2/4 (50%) | 175/300 (58%) | 219/360 (61%) |
| LENIENT and control quiet | 19/26 (73%) | 17/30 (57%) | 36/56 (64%) | 1/4 (25%) | 47/300 (16%) | 84/360 (23%) |

Source: this table is the output of `robustness.py` (recorded in `robustness_output.txt`, checked by a test, and re-run by `run_tests.sh`). The review ran its own independent sweep of the same design and its figures equal these in every cell.

Reading it:

- The strict pinned claim (all 5 seeds lead >= 20, and arm A only on seed 1) holds at 15 of 360 perturbed points, about 4%. In the one-at-a-time sweeps every move of epsilon, cap, tend_window and collapse_below breaks strict B.
- The qualitative effect, arm B warning well ahead of collapse on most seeds, survives most single changes (48 of 56 at the lenient bar), and the mender still narrows for epsilon from 2% to 15% (11 to 19 of 20 seeds EARLY_ALARM), but it survives joint changes much less (46% of all points).
- The sharing-off control is quiet at 61% of all perturbed points (75% one at a time). It is not quiet everywhere: some perturbations make the control's mender narrow too, so "the control never fires" is a property of the tuned point.
- Epsilon 0 gives no narrowing at all (0 of 20 EARLY_ALARM): the rule needs some noise to narrow.

## Exits

| command | result | exit |
|---|---|---|
| `monitor.py SCENARIO DECLARED` | every declared row equals the observed one (`result=MATCH`) | 0 |
| `monitor.py SCENARIO DECLARED` | any field differs (`MISMATCH` lines, `result=MISMATCH`) | 1 |
| `sim.py SCENARIO SEED` | trace printed | 0 |
| either | malformed input: empty stdout, exactly one stderr line `DENY <code>: <detail>` | 2 |

DENY codes: `missing_input`, `bad_json`, `oversized` (over 65536 bytes), `unknown_key`, `missing_key`, `bad_type`, `bad_seed` (a seed that is not an integer, including `"1"`, `1.5`, `true` and a CLI seed like `1.5`; or negative), `bad_value`, `seed_mismatch`, `timeout`. `TIMEOUT={"seconds":60,"on_expiry":"DENY"}`; DENY is the only `on_expiry` value.

## How to run (from this folder)

```
python3 -B monitor.py fixtures/plant/scenario.json fixtures/plant/declared.json
python3 -B sim.py fixtures/plant/scenario.json 1
python3 -B robustness.py | cmp - robustness_output.txt
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-09/w48-role-split-explore-floor/run_tests.sh` runs everything and exits 0.

## Limits

- Synthetic only: a toy commons with invented roles (mender, picker-a, picker-b) and numbered patches, not a reimplementation of the paper's environments, agents or training.
- No figure, number or data from the paper is used or reproduced; its reported decline is the authors' figure and was not re-run here.
- No claim about real agents or real teams: the result shows only that, in this toy, a per-role exploration floor warns before a stock collapse that a group-reward floor mostly misses.
- The parameters were chosen so the toy shows the effect, and the result is sensitive to them (see "Robustness"): the strict 5-seed claim holds in about 4% of perturbed points, and the sharing-off control is quiet in 61%. The 20-seed sweeps are reported in full, including seed 14.
- Arm B fires the same way on the voluntary-narrowing control; only the collapse-aware label separates a narrowing from a true alarm.
- One run per seed; no voting or aggregation across runs or judges.
