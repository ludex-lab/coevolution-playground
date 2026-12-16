# mb-instruction-drift

Exposure vs impact of instruction drift across scripted handoffs, in a stdlib toy.

Inspired by arXiv 2612.21020, "Lost Between Agents: How Do Task Instructions Drift Across LLM Agents?" (CC BY 4.0). That paper introduces CommAudit, which separates how often a constraint changes across agent handoffs (exposure) from how much the change affects the executor (impact), measured with matched repair and control interventions. It reports: "The most frequent change type differs from the one with the largest downstream effect in six of twelve settings." This folder is a small toy inspired by that split. It is not a reproduction: the paper links no code, and no LLM is used here.

## Hypothesis (preregistered; see the note on timing below)

In a stdlib toy where synthetic task specs (each a set of typed constraints) go through a scripted handoff chain of 3-4 hops with per-type drift transforms (drop, paraphrase-weaken, number-change, scope-widen), the most FREQUENT change type is not the highest-IMPACT type in at least one preset setting.

Impact for a type is the mean, over constraints that end the chain drifted with that type, of (executor score after the matched repair that restores that one constraint) minus (executor score after a control repair that restores one random unrelated drifted constraint of the same spec).

The hypothesis was written as one that could fail. With this construction it could not realistically fail: the penalty table fixes the impact top at number_change, so "tops differ" is equivalent to "exposure top is not number_change". In the verification evidence, the impact top is number_change in 399/400 random presets, and the k >= 1 rule had 0 failures in 20,000 random 5-preset draws. The recorded outcome below stays as it was, qualified as near-guaranteed by construction.

## Decision rule (preregistered; see the note on timing below)

- Exposure of a type: the number of drift events of that type logged across all hops and specs of a setting.
- Impact of a type: as defined above.
- Ranks: competition ranks, 1 = largest. Ties share the best rank.
- Top sets: the exposure top is the set of types with the largest exposure; the impact top is the set of types with the largest mean impact. A setting counts as "tops differ" when the two sets are not equal. Using sets means a tie at the top is handled without a tie-break.
- Decision: the hypothesis is **supported** if tops differ in at least one preset setting, and **not supported** otherwise. The result is reported as k/N settings.

## Presets (fixed before the run; see the note on timing below)

Five settings were written into drift_toy.py before the first run and were not changed after results were seen. They vary the hop count and which change type is made more likely. No setting was chosen to make the hypothesis come out one way.

Note on timing: the hypothesis, the decision rule, the presets, the code and results.json were all committed in the same commit. The preregistration is therefore not independently timestamped, and the repository cannot show that the presets were fixed before the results were seen.

| setting | hops | drop | paraphrase_weaken | number_change | scope_widen |
|---|---|---|---|---|---|
| S1_balanced_3hop | 3 | 0.06 | 0.10 | 0.08 | 0.10 |
| S2_paraphrase_heavy_4hop | 4 | 0.03 | 0.30 | 0.05 | 0.08 |
| S3_drop_heavy_3hop | 3 | 0.15 | 0.08 | 0.05 | 0.06 |
| S4_scope_heavy_4hop | 4 | 0.04 | 0.10 | 0.06 | 0.28 |
| S5_number_heavy_4hop | 4 | 0.04 | 0.12 | 0.20 | 0.06 |

Each rate is the per-hop probability that an eligible constraint receives that change.

## Method

- Spec: 9 constraints, with kinds 2 hard_limit, 2 budget, 2 scope, 3 soft_pref.
- Eligible changes per kind: hard_limit and budget can be dropped or number-changed; scope can be dropped or scope-widened; soft_pref can be dropped or paraphrase-weakened.
- Chain: at each hop, every constraint that is not yet dropped draws at most one change from its eligible types, using the setting's rates. A dropped constraint stays dropped. A constraint can change again later to a different type (for example weakened, then dropped); its final state is the last change.
- Executor score: 100 minus a penalty for every constraint whose final state is drifted. Penalties are fixed:

| kind | drop | other change |
|---|---|---|
| hard_limit | 30 | number_change 24 |
| budget | 18 | number_change 14 |
| scope | 12 | scope_widen 8 |
| soft_pref | 3 | paraphrase_weaken 1 |

- Interventions, per constraint that is drifted at the end of the chain:
  - matched repair: restore that one constraint to its original form;
  - control repair: restore one other drifted constraint of the same final spec, chosen uniformly at random; if there is none, the control restores nothing.
- Impact of the constraint = (matched score - drifted score) - (control score - drifted score). The type's impact is the mean over constraints whose final state is that type.
- 300 specs per setting. Seed 20261216, combined with the setting name, through random.Random. Standard library only.

## Reproduce

    python3 -B drift_toy.py            # prints results to stdout
    python3 -B drift_toy.py --write    # rewrites results.json
    python3 -B -m unittest -v
    sha256sum -c SHA256SUMS

## Results

Hypothesis result: **supported**, tops differ in **4/5** settings. In S5, where number-change is the most frequent type, the frequency top and the impact top are the same. This recorded outcome is near-guaranteed by construction; see the qualification below.

| setting | exposure top | impact top | tops differ |
|---|---|---|---|
| S1_balanced_3hop | drop | number_change | yes |
| S2_paraphrase_heavy_4hop | paraphrase_weaken | number_change | yes |
| S3_drop_heavy_3hop | drop | number_change | yes |
| S4_scope_heavy_4hop | scope_widen | number_change | yes |
| S5_number_heavy_4hop | number_change | number_change | no |

Per type (exposure = logged events; measured = constraints ending in that state; gains = mean score gain over the drifted score):

| setting | type | exposure | exposure rank | measured | matched gain | control gain | impact | impact rank |
|---|---|---|---|---|---|---|---|---|
| S1_balanced_3hop | drop | 418 | 1 | 418 | 14.0813 | 11.1866 | 2.8947 | 2 |
| S1_balanced_3hop | paraphrase_weaken | 232 | 2 | 219 | 1.0 | 12.5068 | -11.5068 | 4 |
| S1_balanced_3hop | number_change | 232 | 2 | 222 | 19.045 | 8.9505 | 10.0946 | 1 |
| S1_balanced_3hop | scope_widen | 153 | 4 | 144 | 8.0 | 11.1319 | -3.1319 | 3 |
| S2_paraphrase_heavy_4hop | drop | 297 | 2 | 297 | 13.4848 | 7.4545 | 6.0303 | 2 |
| S2_paraphrase_heavy_4hop | paraphrase_weaken | 654 | 1 | 612 | 1.0 | 8.4428 | -7.4428 | 4 |
| S2_paraphrase_heavy_4hop | number_change | 219 | 3 | 208 | 19.3365 | 5.8558 | 13.4808 | 1 |
| S2_paraphrase_heavy_4hop | scope_widen | 162 | 4 | 154 | 8.0 | 7.1883 | 0.8117 | 3 |
| S3_drop_heavy_3hop | drop | 1052 | 1 | 1052 | 13.8308 | 13.1036 | 0.7272 | 2 |
| S3_drop_heavy_3hop | paraphrase_weaken | 155 | 3 | 124 | 1.0 | 13.7016 | -12.7016 | 4 |
| S3_drop_heavy_3hop | number_change | 158 | 2 | 128 | 19.4688 | 11.625 | 7.8438 | 1 |
| S3_drop_heavy_3hop | scope_widen | 90 | 4 | 78 | 8.0 | 13.4231 | -5.4231 | 3 |
| S4_scope_heavy_4hop | drop | 397 | 2 | 397 | 14.5919 | 10.1184 | 4.4736 | 2 |
| S4_scope_heavy_4hop | paraphrase_weaken | 294 | 3 | 274 | 1.0 | 10.6898 | -9.6898 | 4 |
| S4_scope_heavy_4hop | number_change | 248 | 4 | 230 | 18.7391 | 9.7565 | 8.9826 | 1 |
| S4_scope_heavy_4hop | scope_widen | 406 | 1 | 376 | 8.0 | 10.3271 | -2.3271 | 3 |
| S5_number_heavy_4hop | drop | 412 | 2 | 412 | 14.5558 | 13.6966 | 0.8592 | 2 |
| S5_number_heavy_4hop | paraphrase_weaken | 343 | 3 | 326 | 1.0 | 13.9049 | -12.9049 | 4 |
| S5_number_heavy_4hop | number_change | 677 | 1 | 631 | 18.897 | 11.5214 | 7.3756 | 1 |
| S5_number_heavy_4hop | scope_widen | 123 | 4 | 113 | 8.0 | 13.6903 | -5.6903 | 3 |

Observation: the impact ranking is the same in all five settings (number_change, drop, scope_widen, paraphrase_weaken). The exposure ranking changes with the preset. So in this toy the tops differ exactly when the most frequent type is not number_change. Note also that drop can happen to every constraint while the other types apply only to some kinds, which raises the exposure of drop.

Qualification: the penalty table fixes the impact top at number_change, so "tops differ" is equivalent to "exposure top is not number_change". The k >= 1 decision rule could not realistically fail. Verification evidence: the impact top is number_change in 399/400 random presets, and the rule had 0 failures in 20,000 random 5-preset draws. The recorded outcome "supported, 4/5" is therefore near-guaranteed by construction and is not changed after the fact.

Tests: 10 unittest tests, including a matched-repair-restores-score test and a control-repair-does-not-restore-target test.

## Limits

- Toy only. Drift is scripted with fixed probabilities; there are no LLM agents, and the executor is a fixed penalty table, not a model.
- The penalties were chosen by hand so that hard constraints cost more than soft ones. The stable impact ranking follows entirely from that table, so the 4/5 figure is a property of this toy, not an estimate of the paper's six-of-twelve.
- Impact is measured on final states. A constraint that was weakened and later dropped counts for exposure under both events but is measured only under drop.
- Negative impact means that restoring that type gains less than restoring a random unrelated drifted constraint; it does not mean the change helped.
- One seed and 300 specs per setting; no confidence intervals are computed.
- No judging, and no combination of several judges.
- The control repair restores another drifted constraint of the same spec. This differs from the paper's control, a requirement-preserving stylistic edit whose effect is about +/-0.02.
- The control pool excludes the target constraint, which creates a self-exclusion bias. Across the five settings and four types, the mean control gain ranges from 5.8558 to 13.9049 (results.json `control_gain_mean`), so impact magnitudes are not comparable across settings.
- Ranking by matched gain alone gives the same order as ranking by impact (number_change, drop, scope_widen, paraphrase_weaken) in all five settings, so the control adds nothing to the ranking.

Next test: a new preregistration, committed before its results, with randomized or hidden penalties, a zero-effect stylistic control, and a stronger decision rule than k >= 1.

## Attribution

Inspired by arXiv 2612.21020, "Lost Between Agents: How Do Task Instructions Drift Across LLM Agents?", licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). The quoted sentence is from the paper. This toy is independent work and is not endorsed by the paper's authors.
