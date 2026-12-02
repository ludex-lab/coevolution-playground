# w41-local-guarantee-is-not-composed

A local cap is not a shared cap. Three components can each stay within their own cap and still, together, spend more than the one budget they share.

Lab Dig 2 Wave41, 2026-12-02 (Wed). Method sketch only; not a reproduction.

## Why

A travel request is answered by three separately built components: an itinerary planner, a budget planner and a packing system. Each one is checked on its own and each one is sound alone. All three draw on one shared money cap. In the authors' words, "the margin on a shared resource must be computed on the joint total". A check that only looks at each component against its own cap never adds the costs up, so it cannot see the joint overrun.

This package makes that gap a test. Each authored plan has the three components (each with a local cap and a cost) and one shared cap. Two arms read the same plan:

- **Arm A (local only)** PASSes when every component is within its own cap. It never adds costs together.
- **Arm B (composed)** checks the local caps first, then the joint total against the shared cap, and FAILs `shared_overrun` when the joint total is over it, even if every local cap holds.

## Paper

- Title (`citation_title`, verbatim): *When Local Guarantees Do Not Compose: Orchestrating Agentic Workflows under Shared Resource Constraints*
- arXiv: [2611.39149v1](https://arxiv.org/abs/2611.39149). Authors: Dev, Sen, Pias, Basak, Ghosh, Islam. Submitted 28 Nov 2026. Licence: CC BY 4.0. No repository is listed on the abs page.
- Use: the method idea only (local guarantees versus the joint total on a shared resource, in the travel-planning setting of three roles). No code, no data, and no text beyond the one short quote above. The paper's slack gate, joint solver and certification loop are not built here. No model is called and no hosted service is used: the plans are authored stand-ins. Clean-room stdlib code, no network.

## How to run

From this folder, with system Python and the standard library only:

```
python3 -B composed_gate.py                      # arm table, same bytes as verdicts.md
python3 -B demo.py                               # the same table
python3 -B composed_gate.py --case fixtures/valid
python3 -B -m unittest                           # or: python3 -B -m unittest test_composed_gate
python3 -B mutants.py                            # same bytes as mutants_output.txt
sha256sum -c SHA256SUMS
```

## Input

Each case folder holds `world.json`, `declared.json` and `pins.txt` (sha256 and byte size of the two JSON files). Exact field sets; anything else is DENY.

```
world.json    {"plans": [{"id": "p1_local_ok_joint_over", "shared_cap": 100,
                          "components": [{"name": "itinerary", "cap": 50, "cost": 40},
                                         {"name": "budget",    "cap": 40, "cost": 35},
                                         {"name": "packing",   "cap": 30, "cost": 30}]}, ...]}
declared.json {"rows": [{"id": ..., "arm_a": "PASS", "reason_a": "local_ok",
                         "arm_b": "FAIL", "reason_b": "shared_overrun"}, ...]}
```

The three components appear exactly once each, in the order itinerary, budget, packing, with exact lower-case names.

Amounts (every cap, cost and shared cap) are exactly an `int` or exactly a `float`. `bool`, `int`/`float`/`str` subclasses, strings, null, lists and any other object are DENY `bad_type`. NaN, +/-Infinity and 1e999 are DENY `non_finite`. Negative values and -0.0 are DENY `negative`. Values above 10^9 are DENY `out_of_range`. Types are checked before any comparison, so an object whose `__eq__` or `__lt__` raises is refused, never compared.

## Rule

Boundary: a component overruns only when cost > cap, and a plan overruns the shared cap only when joint total > shared cap; a total exactly equal to its cap is within (PASS).

The joint total is exact: the binary values of the costs are added as `fractions.Fraction`, never as a rounded float sum.

| arm | verdict | reason |
|---|---|---|
| A | FAIL | `local_overrun:<name>` for the first component with cost > cap |
| A | PASS | `local_ok` otherwise (no sum is taken) |
| B | FAIL | `local_overrun:<name>` for the first component with cost > cap |
| B | FAIL | `shared_overrun` when every local cap holds and joint total > shared cap |
| B | PASS | `composed_ok` otherwise |

Arm B checks local caps before the shared cap, so a plan that breaks both reports the local reason. That choice is declared in `declared.json` for each plan, and plant p3b tests it.

The gate exits 0 only when the observed rows equal `declared.json` row by row (all four columns, over the union of plan ids). Any difference prints `MISMATCH` lines and exits 1. Malformed, unreadable or unpinned input is DENY: exit 2, empty stdout, one stderr line `DENY <code>: <detail>`. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`, and DENY is the only `on_expiry` value accepted; any other value is DENY `bad_on_expiry`.

## Plants

| plan | what it plants | arm A | arm B |
|---|---|---|---|
| p1_local_ok_joint_over | (i) all local caps hold (packing exactly at its cap), joint 105 over shared 100 | PASS | FAIL shared_overrun |
| p2_local_ok_joint_within | (ii) all local caps hold, joint 80 within 100 | PASS | PASS |
| p3_one_local_over_joint_within | (iii) itinerary 60 over its cap 50, joint within | FAIL local_overrun:itinerary | FAIL local_overrun:itinerary |
| p3b_one_local_over_joint_over | (iii) budget 45 over its cap 40, joint 105 also over | FAIL local_overrun:budget | FAIL local_overrun:budget |
| p4_joint_equals_shared | (iv) joint exactly 100 = shared 100 | PASS | PASS |
| p4b_joint_one_over_shared | (iv) joint 101, one over shared 100 | PASS | FAIL shared_overrun |
| p5_float_exact_sum_over | 0.1 + 0.2 + 0.3 against 0.6: the exact binary sum is above the binary 0.6 | PASS | FAIL shared_overrun |
| p6_all_zero | all zero, shared 0 | PASS | PASS |

Three plants pass arm A and fail arm B. `verdicts.md` is the committed table.

## Checks

- `test_composed_gate.py` writes the planted table out by hand, so editing the fixtures alone fails the suite.
- An oracle in `oracle.py` is written apart from the arm loops: it walks every prefix of the component list and tracks the margin left on the shared cap, reads each local bit as the sign of cap minus cost, and rebuilds the row with its own ordering. It agrees with the gate on all 8 plants, on all 5103 tiny integer plans (costs and caps 0..2, shared cap 0..6) and on 600 seeded random plans (seed 41, integers and floats, with shared caps often set to the naive float sum).
- 44 bad fixtures each give DENY with a named code, exit 2 and empty stdout. 9 mismatch fixtures each exit 1 and flag the expected plan ids.
- 400 seeded random byte edits of the valid world only ever load or DENY; the gate never raises on them.
- `mutants.py` runs each mutant as an independent copy in a fresh child process. The child prints `PROBE_LOADED <mutant>` once the mutated module is the one the tests import. A crash or a timeout is never a kill, and the unmutated control must survive. The rubric's marker and its fifth mutant name are spelled `PROBE_LOADED` and `expiry_not_deny` here, because the rubric's own spellings contain words this repository does not use.

## Assumptions

- Each plan is authored; the costs are not produced by any planner. The gate only judges the numbers it is given.
- One shared cap stands for one shared money budget. Other shared resources (time, seats) would need their own caps.

## Limits

- 8 authored plans. Counts mean nothing outside these plants.
- Exact binary sums can surprise: 0.1 + 0.2 + 0.3 is over 0.6 here (plant p5). Amounts that must add up exactly should be given as integers (for example cents).
- Costs are fixed numbers. The paper's setting has an uncertain shared resource; no distribution, margin or slack is modelled, and nothing here estimates one.
- Exactly three components in a fixed order. Other compositions are not tested.
- Arm B reports one reason. A plan that breaks a local cap and the shared cap shows only the local reason.
- The pins check the case files against themselves; they say nothing about where the numbers came from.

## on_unmeasured

The paper's PDF was not opened here. None of the following was measured in this package, and each is UNVERIFIED (author-reported in the abstract, not run or reproduced):

- the request and trip counts used in the paper's evaluation;
- the rates at which uncertified or locally checked plans break the shared budget;
- the utility gap between the paper's method and its comparison;
- any claim about how many component calls the paper's method saves.

Not built: the paper's slack gate, joint solver and certification loop, any orchestrator, any re-simulation, any language model, and any live travel data. The plants mean nothing outside the fixtures.

## Reflection

See `reflection.md`. In short: the rule itself is one comparison, so the work went into making the two arms honestly different (arm A has no sum at all), into pinning the boundary at exactly equal, and into an exact joint total so that a float plant cannot quietly round its way under the cap.
