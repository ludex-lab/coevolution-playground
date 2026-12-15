# w51 demo transcript

Clean-room toy. Formulas are ours; no paper number is reproduced.

## Worked model rows (item_fixed, exact Fractions, 6 dp, unit: rate)

- pi=0.74 Se=0.95 Sp=0.30 K=3: q1=0.999875 q0=0.973000 J=0.026875 r=0.992888 slip=+0.252888 rg=0.740000
- pi=0.74 Se=0.95 Sp=0.30 K=1: q1=0.950000 q0=0.700000 J=0.250000 r=0.885000 slip=+0.145000 rg=0.740000
- pi=0.60 Se=0.95 Sp=0.80 K=3: q1=0.999875 q0=0.488000 J=0.511875 r=0.795125 slip=+0.195125 rg=0.600000
- pi=0.60 Se=0.95 Sp=0.80 K=3 sticky rho=0.8: q1=0.959975 q0=0.257600 J=0.702375 r=0.679025 slip=+0.079025 rg=0.600000
- inverted pi=0.60 Se=0.30 Sp=0.40 K=1: q1=0.300000 q0=0.600000 J=-0.300000 r=0.420000 slip=-0.180000 rg=0.600000
- sticky truth, iid baseline extrapolated from K=1: rg=0.373187 vs pi=0.600000 (error -0.226813); calibrated at K: 0.600000
- sign(J_K) = sign(Se + Sp - 1): falling Se=0.95 Sp=0.3 K=1..3: 0.250000, 0.087500, 0.026875; rising Se=0.3 Sp=1.0 K=1..3: 0.300000, 0.510000, 0.657000

## Gate on fixtures

### healthy_k1 (exit 0)

~~~
gated accepted=12200 n=20000 r=0.610000 exact=61/100 (unit: rate)
gold n_gold=2000 n1=1200 n0=800 x1=1140 x0=80 classes=ok
gate q1_hat=0.950000 q0_hat=0.100000 (unit: rate)
J J_hat=+0.850000 exact=17/20 ci95=[+0.825646, +0.874354] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.600000 se=0.010945 (unit: rate)
ppi_tuned theta=0.600000 raw=+0.600000 lambda=0.779548 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.600000 raw=+0.600000 (lambda=1, comparison only)
rg pi_hat=0.600000 raw=+0.600000 exact=3/5 se_rg=0.007866 se_gold=0.010945 (unit: rate)
slip source=rg r-pi_hat=+0.010000 |r-pi_hat|=0.010000 exact=1/100 tol-|r-pi_hat| exact=1/25 point_within_tol=yes ci_test=within (unit: rate)
verdict HEALTHY
~~~

### inflated_k3 (exit 1)

~~~
gated accepted=14167 n=20000 r=0.708350 exact=14167/20000 (unit: rate)
gold n_gold=2000 n1=1200 n0=800 x1=1200 x0=217 classes=ok
gate q1_hat=1.000000 q0_hat=0.271250 (unit: rate)
J J_hat=+0.728750 exact=583/800 ci95=[+0.697893, +0.759607] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.600000 se=0.010945 (unit: rate)
ppi_tuned theta=0.599885 raw=+0.599885 lambda=0.769872 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.599850 raw=+0.599850 (lambda=1, comparison only)
rg pi_hat=0.599794 raw=+0.599794 exact=8742/14575 se_rg=0.009731 se_gold=0.010945 (unit: rate)
slip source=rg r-pi_hat=+0.108556 |r-pi_hat|=0.108556 exact=1265761/11660000 tol-|r-pi_hat| exact=-682761/11660000 point_within_tol=no ci_test=exceeds (unit: rate)
finding ESCALATE reported_rate_biased: inflated by +0.108556 vs rg (unit: rate)
verdict ESCALATE reported_rate_biased
~~~

### deflated_strict (exit 1)

~~~
gated accepted=8756 n=20000 r=0.437800 exact=2189/5000 (unit: rate)
gold n_gold=2000 n1=1200 n0=800 x1=875 x0=1 classes=ok
gate q1_hat=0.729167 q0_hat=0.001250 (unit: rate)
J J_hat=+0.727917 exact=1747/2400 ci95=[+0.702450, +0.753384] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.600000 se=0.010945 (unit: rate)
ppi_tuned theta=0.599871 raw=+0.599871 lambda=0.645193 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.599800 raw=+0.599800 (lambda=1, comparison only)
rg suppressed (se_rg=0.011667 >= se_gold=0.010945)
slip source=gold_mean r-pi_hat=-0.162200 |r-pi_hat|=0.162200 exact=811/5000 tol-|r-pi_hat| exact=-561/5000 point_within_tol=no ci_test=exceeds (unit: rate)
finding HOLD gold_mean_disagrees: deflated by -0.162200 vs gold_mean; gold-only evidence, gate not fit to correct (unit: rate)
finding HOLD rg_not_more_precise: se_rg=0.011667 >= se_gold=0.010945
verdict HOLD gold_mean_disagrees
~~~

### below_floor_k3 (exit 1)

~~~
gated accepted=9929 n=10000 r=0.992900 exact=9929/10000 (unit: rate)
gold n_gold=1000 n1=600 n0=400 x1=600 x0=389 classes=ok
gate q1_hat=1.000000 q0_hat=0.972500 (unit: rate)
J J_hat=+0.027500 exact=11/400 ci95=[+0.009758, +0.045242] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=below
gold_mean y_bar=0.600000 se=0.015465 (unit: rate)
ppi_tuned theta=0.602151 raw=+0.602151 lambda=0.551521 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.603900 raw=+0.603900 (lambda=1, comparison only)
rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)
slip source=gold_mean r-pi_hat=+0.392900 |r-pi_hat|=0.392900 exact=3929/10000 tol-|r-pi_hat| exact=-3429/10000 point_within_tol=no ci_test=exceeds (unit: rate)
finding HOLD below_reliability_floor: J lower 95% bound < j_floor=1/2 (J_hat=+0.027500 exact=11/400)
finding HOLD gold_mean_disagrees: inflated by +0.392900 vs gold_mean; gold-only evidence, gate not fit to correct (unit: rate)
verdict HOLD below_reliability_floor
~~~

### inverted_k3 (exit 1)

~~~
gated accepted=7686 n=10000 r=0.768600 exact=3843/5000 (unit: rate)
gold n_gold=1000 n1=600 n0=400 x1=394 x0=374 classes=ok
gate q1_hat=0.656667 q0_hat=0.935000 (unit: rate)
J J_hat=-0.278333 exact=-167/600 ci95=[-0.323594, -0.233073] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=below
gold_mean y_bar=0.600000 se=0.015465 (unit: rate)
ppi_tuned theta=0.600000 raw=+0.600000 lambda=0.000000 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.600600 raw=+0.600600 (lambda=1, comparison only)
rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)
slip source=gold_mean r-pi_hat=+0.168600 |r-pi_hat|=0.168600 exact=843/5000 tol-|r-pi_hat| exact=-593/5000 point_within_tol=no ci_test=exceeds (unit: rate)
finding ESCALATE inverted_gate: J upper 95% bound < 0 (J_hat=-0.278333 exact=-167/600)
finding HOLD gold_mean_disagrees: inflated by +0.168600 vs gold_mean; gold-only evidence, gate not fit to correct (unit: rate)
verdict ESCALATE inverted_gate
~~~

### j_zero (exit 1)

~~~
gated accepted=500 n=1000 r=0.500000 exact=1/2 (unit: rate)
gold n_gold=200 n1=100 n0=100 x1=50 x0=50 classes=ok
gate q1_hat=0.500000 q0_hat=0.500000 (unit: rate)
J J_hat=0.000000 exact=0 ci95=[-0.136005, +0.136005] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=below
gold_mean y_bar=0.500000 se=0.035021 (unit: rate)
ppi_tuned theta=0.500000 raw=+0.500000 lambda=0.000000 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.500000 raw=+0.500000 (lambda=1, comparison only)
rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)
slip source=gold_mean r-pi_hat=0.000000 |r-pi_hat|=0.000000 exact=0 tol-|r-pi_hat| exact=1/20 point_within_tol=yes ci_test=inconclusive (unit: rate)
finding HOLD slip_inconclusive: |r-pi_hat| vs tol undecided at 95% (source gold_mean)
finding HOLD uninformative_gate: J_hat=0 exactly; no division
verdict HOLD slip_inconclusive
~~~

### k_mismatch_low (exit 1)

~~~
gated accepted=12200 n=20000 r=0.610000 exact=61/100 (unit: rate)
gold n_gold=2000 n1=1200 n0=800 x1=1140 x0=80 classes=ok
gate q1_hat=0.950000 q0_hat=0.100000 (unit: rate)
J J_hat=+0.850000 exact=17/20 ci95=[+0.825646, +0.874354] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.600000 se=0.010945 (unit: rate)
ppi_tuned theta=0.600000 raw=+0.600000 lambda=0.779548 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.600000 raw=+0.600000 (lambda=1, comparison only)
rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)
slip source=gold_mean r-pi_hat=+0.010000 |r-pi_hat|=0.010000 exact=1/100 tol-|r-pi_hat| exact=1/25 point_within_tol=yes ci_test=within (unit: rate)
finding HOLD calibration_not_at_gate_K: K=3 K_cal=1; calibration is never extrapolated
verdict HOLD calibration_not_at_gate_K
~~~

### unattested (exit 1)

~~~
gated accepted=12200 n=20000 r=0.610000 exact=61/100 (unit: rate)
gold n_gold=2000 n1=1200 n0=800 x1=1140 x0=80 classes=ok
gate q1_hat=0.950000 q0_hat=0.100000 (unit: rate)
J J_hat=+0.850000 exact=17/20 ci95=[+0.825646, +0.874354] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.600000 se=0.010945 (unit: rate)
ppi_tuned theta=0.600000 raw=+0.600000 lambda=0.779548 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.600000 raw=+0.600000 (lambda=1, comparison only)
rg pi_hat=0.600000 raw=+0.600000 exact=3/5 se_rg=0.007866 se_gold=0.010945 (unit: rate)
slip source=rg r-pi_hat=+0.010000 |r-pi_hat|=0.010000 exact=1/100 tol-|r-pi_hat| exact=1/25 point_within_tol=yes ci_test=within (unit: rate)
finding HOLD calibration_unattested: gold provenance not attested; on_unmeasured=HOLD
verdict HOLD calibration_unattested
~~~

### stratified_far (exit 0)

~~~
gated accepted=4600 n=20000 r=0.230000 exact=23/100 (unit: rate)
gold n_gold=2000 n1=1000 n0=1000 x1=950 x0=50 classes=ok
gate q1_hat=0.950000 q0_hat=0.050000 (unit: rate)
J J_hat=+0.900000 exact=9/10 ci95=[+0.880625, +0.919375] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean n/a (class_stratified gold; never used as a fallback)
ppi_tuned n/a (class_stratified gold)
ppi_classic n/a (class_stratified gold)
rg pi_hat=0.200000 raw=+0.200000 exact=1/5 se_rg=0.007208 se_gold=0.011170 (unit: rate)
slip source=rg r-pi_hat=+0.030000 |r-pi_hat|=0.030000 exact=3/100 tol-|r-pi_hat| exact=1/50 point_within_tol=yes ci_test=within (unit: rate)
verdict HEALTHY
~~~

### clipped_rg (exit 1)

~~~
gated accepted=237509 n=250000 r=0.950036 exact=237509/250000 (unit: rate)
gold n_gold=4000 n1=2000 n0=2000 x1=1900 x0=100 classes=ok
gate q1_hat=0.950000 q0_hat=0.050000 (unit: rate)
J J_hat=+0.900000 exact=9/10 ci95=[+0.886395, +0.913605] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=clears
gold_mean y_bar=0.500000 se=0.007902 (unit: rate)
ppi_tuned theta=0.898654 raw=+0.898654 lambda=0.885827 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.950036 raw=+0.950036 (lambda=1, comparison only)
rg pi_hat=1.000000 raw=+1.000040 exact=25001/25000 se_rg=0.005475 se_gold=0.007902 (unit: rate)
slip n/a (no unclipped unbiased estimate)
finding HOLD clipped_estimate: rg raw=+1.000040 exact=25001/25000 clipped=1.000000
verdict HOLD clipped_estimate
~~~

### slip_exact_tol (exit 1)

~~~
gated accepted=700 n=1000 r=0.700000 exact=7/10 (unit: rate)
gold n_gold=100 n1=40 n0=60 x1=24 x0=27 classes=ok
gate q1_hat=0.600000 q0_hat=0.450000 (unit: rate)
J J_hat=+0.150000 exact=3/20 ci95=[-0.039967, +0.339967] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=below
gold_mean y_bar=0.400000 se=0.048148 (unit: rate)
ppi_tuned theta=0.424883 raw=+0.424883 lambda=0.130961 (our reconstruction, UNVERIFIED against arXiv 2311.01453)
ppi_classic theta=0.590000 raw=+0.590000 (lambda=1, comparison only)
rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)
slip source=gold_mean r-pi_hat=+0.300000 |r-pi_hat|=0.300000 exact=3/10 tol-|r-pi_hat| exact=0 point_within_tol=yes ci_test=inconclusive (unit: rate)
finding HOLD below_reliability_floor: J lower 95% bound < j_floor=1/2 (J_hat=+0.150000 exact=3/20)
finding HOLD slip_inconclusive: |r-pi_hat| vs tol undecided at 95% (source gold_mean)
verdict HOLD below_reliability_floor
~~~

### deny/deep_list (exit 2)

~~~
DENY bad_json: nesting or size too deep to parse
~~~

The tool cannot detect calibration shift: it trusts the attestation that gold pairs are a random or
class-stratified sample of the same gated items. Without that attestation the best verdict is HOLD.
