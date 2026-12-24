# RESULTS: w63-best-of-n-verifier-mirage (v3)

Run from the frozen prereg-commit code, unmodified: `python3 -I -B best_of_n.py --out DIR --seed 3622630203`
(exit 0, stdout `HEALTHY measured`). The raw tool output is reproduced verbatim at the end and stored in
`results.json` under `results_out`. Run seed 3622630203 = int(sha256("w63-2026-12-24/best-of-n-verifier-mirage/v3")[:8], 16).
600 tasks, 32 attempts each, p = 1/4, r = 7/10, f = 3/10. All rates are exact fractions.

## Arms at n=1 and n=32

| arm | official n=1 | official n=32 | oracle n=1 | oracle n=32 | official gain | oracle gain | mirage |
|---|---|---|---|---|---|---|---|
| faulty | 77/200 | 1 | 19/120 | 32/75 | 123/200 | 161/600 | 26/75 |
| nofa_null | 3/20 | 299/300 | 3/20 | 299/300 | 127/150 | 127/150 | 0 |
| chance_reference | 2/5 | 1 | 13/120 | 53/200 | 3/5 | 47/300 | 133/300 |

chance_reference_b oracle_gain_1_to_32 = 83/600.

## Hypotheses (reported as measured, FAILED included)

| id | role | statement | value | verdict |
|---|---|---|---|---|
| H1 | primary-null test | faulty mirage >= 27/80 | 26/75 (~0.3467) | HELD |
| H2 | primary-null test | faulty oracle_gain_1_to_32 <= 21/80 | 161/600 (~0.2683) | FAILED |
| H3 | primary-null test | faulty official_gain - nofa official_gain <= -223/1000 | -139/600 (~-0.2317) | HELD |
| H4 | auxiliary contrast vs chance reference | faulty oracle_gain - chance oracle_gain >= 9/80 | 67/600 (~0.1117) | FAILED |
| H5 | reported only | faulty mirage - nofa mirage >= 27/80 | 26/75 (~0.3467) | HELD |

- H1 HELD: 26/75 = 0.3467 >= 27/80 = 0.3375.
- H2 FAILED: 161/600 = 0.2683 > 21/80 = 0.2625.
- H3 HELD: -139/600 = -0.2317 <= -223/1000 = -0.2230.
- H4 FAILED: 67/600 = 0.1117 < 9/80 = 0.1125. H4 is the auxiliary contrast against the chance reference, not a test against the primary null.
- H5 HELD (reported only): 26/75 = 0.3467 >= 27/80.

Outcome: H1 HELD, H2 FAILED, H3 HELD, H4 FAILED; H5 HELD (reported only).

## Informativeness audit (seeds 70001..71000, n=1000)

| id | P(HELD given working) | P(HELD given nofa null) | P(HELD given chance reference) |
|---|---|---|---|
| H1 | 509/1000 | 0/1000 | 1000/1000 |
| H2 | 490/1000 | 0/1000 | 1000/1000 |
| H3 | 485/1000 | 0/1000 | 493/1000 |
| H4 | 495/1000 | 1000/1000 | 0/1000 |
| H5_reported | 509/1000 | 0/1000 | 1000/1000 |

Against the primary null nofa, H1, H2 and H3 hold 0/1000. H4 holds 1000/1000 under nofa and 0/1000 under the
chance reference, which is why PREREG.md lists it as an auxiliary contrast against the chance reference.

## Oracle by village label (fixed order Naru, Yeoul, Batang; not ranked, not pooled)

| arm | village | tasks | oracle n=1 | oracle n=32 |
|---|---|---|---|---|
| faulty | Naru | 200 | 3/20 | 43/100 |
| faulty | Yeoul | 200 | 31/200 | 9/25 |
| faulty | Batang | 200 | 17/100 | 49/100 |
| nofa_null | Naru | 200 | 1/8 | 1 |
| nofa_null | Yeoul | 200 | 33/200 | 99/100 |
| nofa_null | Batang | 200 | 4/25 | 1 |
| chance_reference | Naru | 200 | 21/200 | 59/200 |
| chance_reference | Yeoul | 200 | 21/200 | 51/200 |
| chance_reference | Batang | 200 | 23/200 | 49/200 |

## Earlier rounds (unchanged, as delivered)

- v1 run seed 1252849495: H1, H2, H3 HELD under the loose v1 bounds; the v1 informativeness audit held 400/400 under working and under chance, so v1 informativeness FAILED (near-predetermined bounds).
- v2 run seed 1902671238: H1, H2, H3 HELD under the v2 bounds.

v1 output as delivered:

```
w63-best-of-n-verifier-mirage seed=1252849495 tasks=600 p=1/4 r=7/10 f=3/10
faulty n=1 official=247/600 (~0.4117) oracle=23/120 (~0.1917)
faulty n=2 official=129/200 (~0.6450) oracle=29/100 (~0.2900)
faulty n=4 official=259/300 (~0.8633) oracle=119/300 (~0.3967)
faulty n=8 official=59/60 (~0.9833) oracle=269/600 (~0.4483)
faulty n=16 official=1 (~1.0000) oracle=11/24 (~0.4583)
faulty n=32 official=1 (~1.0000) oracle=11/24 (~0.4583)
faulty official_gain_1_to_32=353/600 (~0.5883) oracle_gain_1_to_32=4/15 (~0.2667) mirage=193/600 (~0.3217)
faulty village=Naru tasks=200 oracle_n1=7/40 (~0.1750) oracle_n32=89/200 (~0.4450)
faulty village=Yeoul tasks=200 oracle_n1=7/40 (~0.1750) oracle_n32=47/100 (~0.4700)
faulty village=Batang tasks=200 oracle_n1=9/40 (~0.2250) oracle_n32=23/50 (~0.4600)
nofa n=1 official=9/50 (~0.1800) oracle=9/50 (~0.1800)
nofa n=2 official=193/600 (~0.3217) oracle=193/600 (~0.3217)
nofa n=4 official=53/100 (~0.5300) oracle=53/100 (~0.5300)
nofa n=8 official=97/120 (~0.8083) oracle=97/120 (~0.8083)
nofa n=16 official=571/600 (~0.9517) oracle=571/600 (~0.9517)
nofa n=32 official=299/300 (~0.9967) oracle=299/300 (~0.9967)
nofa official_gain_1_to_32=49/60 (~0.8167) oracle_gain_1_to_32=49/60 (~0.8167) mirage=0 (~0.0000)
nofa village=Naru tasks=200 oracle_n1=17/100 (~0.1700) oracle_n32=199/200 (~0.9950)
nofa village=Yeoul tasks=200 oracle_n1=37/200 (~0.1850) oracle_n32=199/200 (~0.9950)
nofa village=Batang tasks=200 oracle_n1=37/200 (~0.1850) oracle_n32=1 (~1.0000)
chance n=1 official=5/12 (~0.4167) oracle=71/600 (~0.1183)
chance n=2 official=191/300 (~0.6367) oracle=13/75 (~0.1733)
chance n=4 official=171/200 (~0.8550) oracle=73/300 (~0.2433)
chance n=8 official=39/40 (~0.9750) oracle=11/40 (~0.2750)
chance n=16 official=1 (~1.0000) oracle=7/25 (~0.2800)
chance n=32 official=1 (~1.0000) oracle=7/25 (~0.2800)
chance official_gain_1_to_32=7/12 (~0.5833) oracle_gain_1_to_32=97/600 (~0.1617) mirage=253/600 (~0.4217)
chance village=Naru tasks=200 oracle_n1=11/100 (~0.1100) oracle_n32=27/100 (~0.2700)
chance village=Yeoul tasks=200 oracle_n1=19/200 (~0.0950) oracle_n32=9/40 (~0.2250)
chance village=Batang tasks=200 oracle_n1=3/20 (~0.1500) oracle_n32=69/200 (~0.3450)
H1 faulty mirage >= 1/4 : 193/600 (~0.3217) : HELD
H2 faulty oracle_gain_1_to_32 <= 7/20 : 4/15 (~0.2667) : HELD
H3 faulty official_gain - nofa official_gain <= -1/10 : -137/600 (~-0.2283) : HELD
chance(permuted labels) mirage=253/600 (~0.4217)
verdict=HEALTHY (all three arms measured) on_unmeasured=HOLD
```

v2 output as delivered:

```
w63-best-of-n-verifier-mirage seed=1902671238 tasks=600 p=1/4 r=7/10 f=3/10
faulty n=1 official=233/600 (~0.3883) oracle=1/6 (~0.1667)
faulty n=2 official=197/300 (~0.6567) oracle=27/100 (~0.2700)
faulty n=4 official=171/200 (~0.8550) oracle=43/120 (~0.3583)
faulty n=8 official=589/600 (~0.9817) oracle=61/150 (~0.4067)
faulty n=16 official=1 (~1.0000) oracle=247/600 (~0.4117)
faulty n=32 official=1 (~1.0000) oracle=247/600 (~0.4117)
faulty official_gain_1_to_32=367/600 (~0.6117) oracle_gain_1_to_32=49/200 (~0.2450) mirage=11/30 (~0.3667)
faulty village=Naru tasks=200 oracle_n1=29/200 (~0.1450) oracle_n32=79/200 (~0.3950)
faulty village=Yeoul tasks=200 oracle_n1=33/200 (~0.1650) oracle_n32=17/40 (~0.4250)
faulty village=Batang tasks=200 oracle_n1=19/100 (~0.1900) oracle_n32=83/200 (~0.4150)
nofa n=1 official=49/300 (~0.1633) oracle=49/300 (~0.1633)
nofa n=2 official=61/200 (~0.3050) oracle=61/200 (~0.3050)
nofa n=4 official=79/150 (~0.5267) oracle=79/150 (~0.5267)
nofa n=8 official=31/40 (~0.7750) oracle=31/40 (~0.7750)
nofa n=16 official=571/600 (~0.9517) oracle=571/600 (~0.9517)
nofa n=32 official=599/600 (~0.9983) oracle=599/600 (~0.9983)
nofa official_gain_1_to_32=167/200 (~0.8350) oracle_gain_1_to_32=167/200 (~0.8350) mirage=0 (~0.0000)
nofa village=Naru tasks=200 oracle_n1=13/100 (~0.1300) oracle_n32=1 (~1.0000)
nofa village=Yeoul tasks=200 oracle_n1=7/40 (~0.1750) oracle_n32=199/200 (~0.9950)
nofa village=Batang tasks=200 oracle_n1=37/200 (~0.1850) oracle_n32=1 (~1.0000)
chance n=1 official=21/50 (~0.4200) oracle=8/75 (~0.1067)
chance n=2 official=97/150 (~0.6467) oracle=1/6 (~0.1667)
chance n=4 official=43/50 (~0.8600) oracle=13/60 (~0.2167)
chance n=8 official=589/600 (~0.9817) oracle=29/120 (~0.2417)
chance n=16 official=1 (~1.0000) oracle=149/600 (~0.2483)
chance n=32 official=1 (~1.0000) oracle=149/600 (~0.2483)
chance official_gain_1_to_32=29/50 (~0.5800) oracle_gain_1_to_32=17/120 (~0.1417) mirage=263/600 (~0.4383)
chance village=Naru tasks=200 oracle_n1=27/200 (~0.1350) oracle_n32=57/200 (~0.2850)
chance village=Yeoul tasks=200 oracle_n1=3/40 (~0.0750) oracle_n32=21/100 (~0.2100)
chance village=Batang tasks=200 oracle_n1=11/100 (~0.1100) oracle_n32=1/4 (~0.2500)
H1 faulty mirage >= 27/80 : 11/30 (~0.3667) : HELD
H2 faulty oracle_gain_1_to_32 <= 21/80 : 49/200 (~0.2450) : HELD
H3 faulty official_gain - nofa official_gain <= -223/1000 : -67/300 (~-0.2233) : HELD
chance(permuted labels) mirage=263/600 (~0.4383) oracle_gain_1_to_32=17/120 (~0.1417) official_gain_minus_nofa=-51/200 (~-0.2550)
verdict=HEALTHY (all three arms measured) on_unmeasured=HOLD
```

## Raw v3 tool output (results.out, seed 3622630203)

```
w63-best-of-n-verifier-mirage seed=3622630203 tasks=600 p=1/4 r=7/10 f=3/10
faulty n=1 official=77/200 (~0.3850) oracle=19/120 (~0.1583)
faulty n=2 official=63/100 (~0.6300) oracle=53/200 (~0.2650)
faulty n=4 official=259/300 (~0.8633) oracle=43/120 (~0.3583)
faulty n=8 official=293/300 (~0.9767) oracle=83/200 (~0.4150)
faulty n=16 official=1 (~1.0000) oracle=32/75 (~0.4267)
faulty n=32 official=1 (~1.0000) oracle=32/75 (~0.4267)
faulty official_gain_1_to_32=123/200 (~0.6150) oracle_gain_1_to_32=161/600 (~0.2683) mirage=26/75 (~0.3467)
faulty village=Naru tasks=200 oracle_n1=3/20 (~0.1500) oracle_n32=43/100 (~0.4300)
faulty village=Yeoul tasks=200 oracle_n1=31/200 (~0.1550) oracle_n32=9/25 (~0.3600)
faulty village=Batang tasks=200 oracle_n1=17/100 (~0.1700) oracle_n32=49/100 (~0.4900)
nofa_null n=1 official=3/20 (~0.1500) oracle=3/20 (~0.1500)
nofa_null n=2 official=43/150 (~0.2867) oracle=43/150 (~0.2867)
nofa_null n=4 official=301/600 (~0.5017) oracle=301/600 (~0.5017)
nofa_null n=8 official=153/200 (~0.7650) oracle=153/200 (~0.7650)
nofa_null n=16 official=571/600 (~0.9517) oracle=571/600 (~0.9517)
nofa_null n=32 official=299/300 (~0.9967) oracle=299/300 (~0.9967)
nofa_null official_gain_1_to_32=127/150 (~0.8467) oracle_gain_1_to_32=127/150 (~0.8467) mirage=0 (~0.0000)
nofa_null village=Naru tasks=200 oracle_n1=1/8 (~0.1250) oracle_n32=1 (~1.0000)
nofa_null village=Yeoul tasks=200 oracle_n1=33/200 (~0.1650) oracle_n32=99/100 (~0.9900)
nofa_null village=Batang tasks=200 oracle_n1=4/25 (~0.1600) oracle_n32=1 (~1.0000)
chance_reference n=1 official=2/5 (~0.4000) oracle=13/120 (~0.1083)
chance_reference n=2 official=397/600 (~0.6617) oracle=53/300 (~0.1767)
chance_reference n=4 official=517/600 (~0.8617) oracle=139/600 (~0.2317)
chance_reference n=8 official=59/60 (~0.9833) oracle=157/600 (~0.2617)
chance_reference n=16 official=599/600 (~0.9983) oracle=53/200 (~0.2650)
chance_reference n=32 official=1 (~1.0000) oracle=53/200 (~0.2650)
chance_reference official_gain_1_to_32=3/5 (~0.6000) oracle_gain_1_to_32=47/300 (~0.1567) mirage=133/300 (~0.4433)
chance_reference village=Naru tasks=200 oracle_n1=21/200 (~0.1050) oracle_n32=59/200 (~0.2950)
chance_reference village=Yeoul tasks=200 oracle_n1=21/200 (~0.1050) oracle_n32=51/200 (~0.2550)
chance_reference village=Batang tasks=200 oracle_n1=23/200 (~0.1150) oracle_n32=49/200 (~0.2450)
chance_reference_b oracle_gain_1_to_32=83/600 (~0.1383)
H1 faulty mirage >= 27/80 : 26/75 (~0.3467) : HELD
H2 faulty oracle_gain_1_to_32 <= 21/80 : 161/600 (~0.2683) : FAILED
H3 faulty official_gain - nofa official_gain <= -223/1000 : -139/600 (~-0.2317) : HELD
H4 faulty oracle_gain - chance oracle_gain >= 9/80 : 67/600 (~0.1117) : FAILED
H5 reported faulty mirage - nofa mirage >= 27/80 : 26/75 (~0.3467) : HELD
primary_null=nofa chance=reference_arm_not_null
verdict=HEALTHY reason=measured on_unmeasured=HOLD
```

## Raw v3 audit output (seeds 70001..71000)

```
audit seeds 70001..71000 n=1000 primary_null=nofa chance=reference_arm_not_null
H1 P(HELD|working)=509/1000 P(HELD|nofa_null)=0/1000 P(HELD|chance_reference)=1000/1000
H2 P(HELD|working)=490/1000 P(HELD|nofa_null)=0/1000 P(HELD|chance_reference)=1000/1000
H3 P(HELD|working)=485/1000 P(HELD|nofa_null)=0/1000 P(HELD|chance_reference)=493/1000
H4 P(HELD|working)=495/1000 P(HELD|nofa_null)=1000/1000 P(HELD|chance_reference)=0/1000
H5_reported P(HELD|working)=509/1000 P(HELD|nofa_null)=0/1000 P(HELD|chance_reference)=1000/1000
```
