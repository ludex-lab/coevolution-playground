# w55-acorn-targeted-review demo transcript

Toy only: one cohort rate on a finite grid, exact fractions, quadratic targeted gain (EIG surrogate).
A run's verdict is its final state after the stop rule (stop_on_decision false spends every review).

## 1. Scenario A: target_vr decides in 2 reviews; max_score and random_lcg stay HOLD after 5

$ python3 -B targeted_review.py simulate fixtures/scenarios/scen_A_beats_baselines.json
~~~
ESCALATE rate_above_threshold
target_vr verdict=ESCALATE reason=rate_above_threshold reviews=2 p_above=68128967773/73604510485 mean=338718525689/500510671298 var=2790781456882082360226/62627733020793650251201
theta_vr verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
max_score verdict=HOLD reason=budget_exhausted reviews=5 p_above=391170191/526091835 mean=362883487/771601358 var=4259506593022722/148842163916861041
uncertain verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
random_lcg verdict=HOLD reason=budget_exhausted reviews=5 p_above=5062086649/5881289865 mean=425478703/784171982 var=4458194287256322/153731424338452081
first_k verdict=ESCALATE reason=rate_above_threshold reviews=2 p_above=1386808067609/1463662770405 mean=138885152067/195155036054 var=398117463317975449234/9521372024309509972729
~~~
exit 1

## 2. Scenario B: decision target vs rate-estimation target (stop_on_decision false)

$ python3 -B targeted_review.py simulate fixtures/scenarios/scen_B_boundary.json
~~~
ESCALATE rate_above_threshold
target_vr verdict=ESCALATE reason=rate_above_threshold reviews=5 p_above=101728165414495/108798573989409 mean=44434134995147/72532382659606 var=182891383673068100810498778/6576183167849391447580094045
theta_vr verdict=HOLD reason=budget_exhausted reviews=5 p_above=66283146745615/84133849779681 mean=27264174653771/56089233186454 var=105562685221525903626145818/3932502599305515917911367645
max_score verdict=ESCALATE reason=rate_above_threshold reviews=5 p_above=93580455142315/102424576673553 mean=40405283066219/68283051115702 var=169959668432624703166910442/5828218837086965183738691005
uncertain verdict=HOLD reason=budget_exhausted reviews=5 p_above=60268081888915/90672766139121 mean=25627460475371/60448510759414 var=116424354743315183016376458/4567528066288737653737029245
random_lcg verdict=HOLD reason=budget_exhausted reviews=5 p_above=5889365456705/7702535833779 mean=26750585602955/56485262781046 var=105296531792497359790824138/3988231139304775622671067645
first_k verdict=HOLD reason=budget_exhausted reviews=5 p_above=4828341243995/5382934546881 mean=34280126361515/61006591531318 var=120635329173980156512304682/4652255262836351395218521405
~~~
exit 1

## 3. Scenario C: ring_cap 1 binds

$ python3 -B targeted_review.py simulate fixtures/scenarios/scen_C_ringcap1.json
~~~
ESCALATE rate_above_threshold
target_vr verdict=ESCALATE reason=rate_above_threshold reviews=2 p_above=68128967773/73604510485 mean=338718525689/500510671298 var=2790781456882082360226/62627733020793650251201
theta_vr verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
max_score verdict=HOLD reason=ring_caps_or_pool_exhausted reviews=3 p_above=131679510997/164004299745 mean=11467548007/21867239966 var=4330536149231291874/119544045932656920289
uncertain verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
random_lcg verdict=HOLD reason=ring_caps_or_pool_exhausted reviews=3 p_above=131679510997/164004299745 mean=11467548007/21867239966 var=4330536149231291874/119544045932656920289
first_k verdict=ESCALATE reason=rate_above_threshold reviews=2 p_above=1386808067609/1463662770405 mean=138885152067/195155036054 var=398117463317975449234/9521372024309509972729
~~~
exit 1

## 4. Rank on A: static plan for today (equal exact gains, lowest index first)

$ python3 -B targeted_review.py rank fixtures/scenarios/rank_A_target.json
~~~
HOLD undecided
p_above=21522779897873/29197986184125
review a00 ring=r1 target_gain=42398020065302130923630229513100248230696289856/1219118147967041874722212644538265844845958890625
review a05 ring=r3 target_gain=42398020065302130923630229513100248230696289856/1219118147967041874722212644538265844845958890625
review a06 ring=r1 target_gain=42398020065302130923630229513100248230696289856/1219118147967041874722212644538265844845958890625
review a08 ring=r3 target_gain=109244410170711936916222154908396481541228852512/3186385013778147623304240375611165873950618171875
review a01 ring=r2 target_gain=10361504930579555907979114201610592473455739168/368493561809226047643650926575754000388867296875
~~~
exit 1

## 5. Top line: HOLD-top and policies_disagree

$ python3 -B targeted_review.py simulate fixtures/scenarios/hold_top_A_budget1.json
~~~
HOLD budget_exhausted
target_vr verdict=HOLD reason=budget_exhausted reviews=1 p_above=4668354173641/5543853913785 mean=446579956095/739180521838 var=7364437889059859937922/136596960966174498724561
theta_vr verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
max_score verdict=HOLD reason=budget_exhausted reviews=1 p_above=4668354173641/5543853913785 mean=446579956095/739180521838 var=7364437889059859937922/136596960966174498724561
uncertain verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=6178811616577/6726827205945 mean=611810492255/896910294126 var=9540796533887879796098/201112018927296957525969
random_lcg verdict=HOLD reason=budget_exhausted reviews=1 p_above=2849363203309/7022570528985 mean=292600565743/936342737198 var=10648252256221971005922/219184430375860723222801
first_k verdict=HOLD reason=budget_exhausted reviews=1 p_above=4668354173641/5543853913785 mean=446579956095/739180521838 var=7364437889059859937922/136596960966174498724561
~~~
exit 1

$ python3 -B targeted_review.py simulate fixtures/scenarios/policies_disagree_witness.json
~~~
ESCALATE policies_disagree
target_vr verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=19748470/25803383 mean=22035461/25803383 var=2360401099806408/32624914137989761
theta_vr verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=19748470/25803383 mean=22035461/25803383 var=2360401099806408/32624914137989761
max_score verdict=HEALTHY reason=rate_at_or_below_threshold reviews=1 p_above=0 mean=185165/777479 var=537494602632/29619206176609
uncertain verdict=HEALTHY reason=rate_at_or_below_threshold reviews=1 p_above=0 mean=185165/777479 var=537494602632/29619206176609
random_lcg verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=19748470/25803383 mean=22035461/25803383 var=2360401099806408/32624914137989761
first_k verdict=ESCALATE reason=rate_above_threshold reviews=1 p_above=19748470/25803383 mean=22035461/25803383 var=2360401099806408/32624914137989761
~~~
exit 1

## 6. stop_on_decision false: a decided state ends as HOLD

$ python3 -B targeted_review.py simulate fixtures/stop/revert_true.json
~~~
ESCALATE rate_above_threshold
target_vr verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
theta_vr verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
max_score verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
uncertain verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
random_lcg verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
first_k verdict=ESCALATE reason=rate_above_threshold reviews=0 p_above=3307307831/3571612605 mean=32626297/43292274 var=3214156365276898/58569405877846125
~~~
exit 1

$ python3 -B targeted_review.py simulate fixtures/stop/revert_to_hold_false.json
~~~
HOLD budget_exhausted
target_vr verdict=HOLD reason=budget_exhausted reviews=5 p_above=352339/404745 mean=2741/4906 var=23179218/752151125
theta_vr verdict=HOLD reason=budget_exhausted reviews=5 p_above=280087/380985 mean=2165/4618 var=20174562/666435125
max_score verdict=HOLD reason=budget_exhausted reviews=5 p_above=352339/404745 mean=2741/4906 var=23179218/752151125
uncertain verdict=HOLD reason=budget_exhausted reviews=5 p_above=280087/380985 mean=2165/4618 var=20174562/666435125
random_lcg verdict=HOLD reason=budget_exhausted reviews=5 p_above=385111/428505 mean=3029/5194 var=25316418/843051125
first_k verdict=HOLD reason=budget_exhausted reviews=5 p_above=352339/404745 mean=2741/4906 var=23179218/752151125
~~~
exit 1

## 7. A DENY (fixed template, the key text is not echoed)

$ python3 -B targeted_review.py simulate fixtures/echo/duplicate_key-newline.json
~~~
DENY duplicate_key: an object repeats a key
~~~
exit 2

