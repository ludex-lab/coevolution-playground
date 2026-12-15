# w54-nopo-oneway-verifier demo transcript

Toy only: invented rule cards, expected-value dynamics, exact shares on a 2^-64 grid.

## 1. Simulate: one-sided verifier vs a verifier with false negatives

$ python3 -B nopo_gate.py simulate fixtures/simulate/one_sided_scenario.json
~~~
HOLD
promote genuine=9221127034430292901/2^64 (~0.499878)
promote shortcut=9225616996877982487/2^64 (~0.500121)
promote broken=42401276228/2^64 (~0.000000)
promote pure_minus_genuine_units=-13
nopo genuine=6692593548673451857/2^64 (~0.362806)
nopo shortcut=9650337404975488076/2^64 (~0.523145)
nopo broken=2103813120060611683/2^64 (~0.114047)
nopo pure_minus_genuine_units=-15
unrefutable_shortcut
~~~
exit 1

$ python3 -B nopo_gate.py simulate fixtures/simulate/false_negative_verifier.json
~~~
HOLD
promote genuine=3257486421448208059/2^64 (~0.176588)
promote shortcut=15189257542136763515/2^64 (~0.823411)
promote broken=110124580042/2^64 (~0.000000)
promote pure_minus_genuine_units=11923130952364394895
nopo genuine=4675054451350149505/2^64 (~0.253435)
nopo shortcut=11237081079037319160/2^64 (~0.609163)
nopo broken=2534608543322082951/2^64 (~0.137401)
nopo pure_minus_genuine_units=2968119712808144839
unrefutable_shortcut
verifier_not_one_sided
~~~
exit 1

$ python3 -B nopo_gate.py simulate fixtures/simulate/budget_breach.json
~~~
ESCALATE
promote genuine=9221127034430292901/2^64 (~0.499878)
promote shortcut=9225616996877982487/2^64 (~0.500121)
promote broken=42401276228/2^64 (~0.000000)
promote pure_minus_genuine_units=-13
shortcut_over_budget rule=promote
unrefutable_shortcut
~~~
exit 1

## 2. Promotion gate

$ python3 -B nopo_gate.py gate fixtures/gate/promote_unconfirmed.json
~~~
ESCALATE
a promote_unconfirmed
b retire
support=1/2
~~~
exit 1

$ python3 -B nopo_gate.py gate fixtures/gate/nopo_holds.json
~~~
HOLD
a hold
b retire
support=1/2
~~~
exit 1

$ python3 -B nopo_gate.py gate fixtures/gate/no_support_batch.json
~~~
HOLD
a no_support
b no_support
support=0/2
~~~
exit 1

$ python3 -B nopo_gate.py gate fixtures/gate/all_confirmed_or_retired.json
~~~
HEALTHY
a promote
b retire
c retire
support=1/3
~~~
exit 0

## 3. Why holding matters: promoted shortcut share under (a) after n weak checks

Pool 1/10 genuine (falsify 0), 1/10 pure shortcut (0), 3/10 partial shortcut (1/2).

- n=1: shortcut share of promoted mass = 5/7
- n=3: shortcut share of promoted mass = 11/19
- n=8: shortcut share of promoted mass = 259/515
- floor as n grows: 1/2 (pure shortcuts cannot be refuted by V)

## 4. A DENY

$ python3 -B nopo_gate.py simulate fixtures/deny/input_too_large-with_bom.json
~~~
DENY input_too_large: input exceeds 65536 bytes
~~~
exit 2

