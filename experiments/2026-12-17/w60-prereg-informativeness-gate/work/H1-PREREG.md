# W60 H1 preregistration: are pilot-fed gate predictions calibrated?

Written 2026-12-17 (KST) before any H1 run with the seeds below. Clean-room, synthetic, stdlib only.

## Question
The informativeness gate (gate.py) takes stated unit rates and returns exact P(HELD). In practice the rates come from
a pilot. Is the gate's prediction, fed with pilot rates, close to the HELD frequency actually seen in a fresh main run?

## Design (fixed here)
- Toy: 5 settings per experiment. Each setting has 4 types with effects gap*{0,1,2,3} in a random order; each estimate
  is effect + sum of 4 uniform integers in [-10, 10]. A setting is recovered when the top-effect type has the unique
  highest estimate (a tie is not recovered). Full arm gap 18, half arm gap 9.
- Rule under test: HELD iff at least 4 of 5 settings are recovered. Chance unit rate 1/4.
- Pilot: random.Random(762603805), 400 setting trials full arm, then 400 half arm. Unit rates c/400 go to gate.py.
- Main: random.Random(567537668), 200 replications of 5 settings full arm, then 200 half arm.
- Seeds drawn with secrets at 2026-12-17 15:09:56 KST; not in #208 seeds (20261217, 51720361, 8112026) and above
  the W59 range 1..200.

## Hypotheses (bounds could FAIL)
- H1a: |observed HELD frequency (full arm) - gate prediction from the pilot full rate| <= 1/20.
- H1b: |observed HELD frequency (half arm) - gate prediction from the pilot half rate| <= 1/20.
- H1 HELD iff H1a and H1b both hold; otherwise FAILED. Each is reported on its own, FAILED as is.

## Informativeness, stated before the run (gate.py on fixtures/s10_h1_informativeness.json)
Design point: predicted P = 1/2 (widest binomial spread), window 90..110 of 200.
Scenarios per arm: working = prediction calibrated (unit 1/2); half = off by the tolerance (unit 11/20);
chance = off by three times the tolerance (unit 13/20). Arms independent.
- Per arm: P(HELD | working) ~0.862633, P(HELD | half) ~0.525540, P(HELD | chance) ~0.002206.
- Rule (both arms): P(HELD | working) ~0.744136, P(HELD | half) ~0.276193, P(HELD | chance) ~0.000005.
- Gate verdict: HEALTHY informative (bounds certain_ceiling 19/20, power_floor 1/2, chance_ceiling 1/20,
  separation_floor 1/5).
- Caveat: these figures assume the pilot rate is exact. Pilot error lowers P(HELD | working); that is exactly what H1 tests.

## Pinned files (sha256)
- gate.py 777332979b42949ae20c38da8cb37b6840f76164bc9f0e39be29b5a09f302cb7
- h1.py 32e3143b055004e4fa47b6bda882f9dd7a9b23f7d24f8bd5a32147a59bee55cb
