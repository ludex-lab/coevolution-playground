# mb-indexical-memory-merges: context-dependent reference merges in agent memory (stdlib toy)

Source idea: [arXiv 2612.25673](https://arxiv.org/abs/2612.25673), "My Mom Is Not Your Mom: Measuring False Merges of Context-Dependent Reference in Agent Memory" (paper CC BY 4.0; the linked code is Apache 2.0 and the linked data is CC BY 4.0).
Clean-room stdlib toy on synthetic data only. It is not a reproduction of the paper: no paper code, no paper data and no model memory system was run. Only the paired relative-vs-explicit idea is borrowed.

## Objective
Measure whether simple memory stores merge or misfile facts when speakers use context-dependent references ("my brother", "your brother", "our brother") instead of explicit names ("Kira's brother"), and whether context scoping (quote attribution, @addressee tags, abstaining on ambiguous turns) removes those errors.

## Benchmark
- 4 strata x 30 paired histories = 120 pairs, 4 facts per pair, seed 20261218 (SEEDS.json).
- Each pair has a relative variant and an explicit variant with the same ground-truth (owner, relation) -> value facts and the same probes.
- Stratum 1 direct_first_person: two speakers, "my <relation>".
- Stratum 2 reciprocal_second_person: two speakers alternate, "your <relation>".
- Stratum 3 quoted_relayed_speech: '<A>: <B> told me, "my <relation> ..."', where "my" belongs to <B>.
- Stratum 4 group_chat_ambiguous: three-speaker room; three "your <relation>" facts plus one shared "our <relation>" room fact. Each turn has an @Name / @all cue with probability 0.6. In this dataset 41 of 120 stratum 4 turns (34.2%) omit the cue; 34 of those are unaddressed "your" turns.
- Stores: phrase_keyed (indexical facts keyed by surface relation only), speaker_only (speaker / last other speaker / room binding, no quote or @ parsing), context_scoped (quote attribution, @Name tags, abstains on unaddressed three-speaker "your").

## Preregistration
PREREG.md, SEEDS.json, generate.py, stores.py, score.py and check.py were committed together before histories.jsonl, metrics.json and check.out existed. commit_order_check.py checks this from git history.

| criterion | kind | rule | result |
|---|---|---|---|
| M1 | mechanism sanity check | strata 1-2: phrase_keyed false-merge write delta >= +0.40 and wrong-speaker delta >= +0.40, CI lows > 0 | HELD |
| H1 | quoted speech, largely fixed by construction | stratum 3: speaker_only wrong-speaker delta >= +0.25 and context_scoped reduction >= 0.20, CI excludes 0 | HELD |
| H2 | stress test, three-speaker ceiling | stratum 4: context_scoped relative total miss <= 0.15 and relative-explicit gap <= 0.05 | FAILED |

## Results
Total retrieval miss rate (wrong-speaker + abstain/missing), relative / explicit:

| stratum | phrase_keyed | speaker_only | context_scoped |
|---|---|---|---|
| direct_first_person | 0.500 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| reciprocal_second_person | 0.500 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| quoted_relayed_speech | 0.500 / 0.000 | 1.000 / 0.000 | 0.000 / 0.000 |
| group_chat_ambiguous | 0.000 / 0.000 | 0.450 / 0.000 | 0.283 / 0.000 |
| all | 0.375 / 0.000 | 0.363 / 0.000 | 0.071 / 0.000 |

- M1 HELD: phrase_keyed false-merge write delta 0.500 (95% CI [0.500, 0.500]) and wrong-speaker delta 0.500 (95% CI [0.500, 0.500]). In this toy the false-merge write error is measured through retrieval, so it equals the wrong-speaker retrieval error.
- H1 HELD: speaker_only stratum 3 wrong-speaker delta 1.000; context_scoped reduces the relative wrong-speaker rate from 1.000 to 0.000, reduction 1.000 (95% CI [1.000, 1.000]).
- H2 FAILED, reported as it is: context_scoped stratum 4 relative total miss 0.283 (abstain/missing 0.283, wrong-speaker 0.000), explicit 0.000, gap 0.283. The misses are exactly the 34 unaddressed "your" facts (34/120), where the store abstains instead of guessing. Abstaining avoids wrong-speaker answers but the abstentions themselves exceed both thresholds. No generator, store or threshold was changed after seeing this.
- Descriptive: in stratum 4 phrase_keyed has total miss 0.000, because each relation occurs once per pair there, so a relation-only slot is never overwritten. speaker_only stratum 4 relative total miss is 0.450, all missing: it ignores @Name tags and binds "your" to the last other speaker (or writes nothing when no other speaker has spoken yet), so the fact often lands under a different owner and the probe for the true owner finds nothing stored.

## Power and predetermination audit
score.py regenerates 2000 synthetic datasets (data seeds 51218 + k) and evaluates the criteria on point estimates.

| criterion | share of 2000 regenerated datasets where it holds | reading |
|---|---|---|
| M1 | 1.000 | sanity check; about 100% expected for a working phrase_keyed store; not evidence |
| H1 | 1.000 | fixed by construction for stores that follow the definitions; holding is weak evidence |
| H2 | 0.000 | context_scoped relative total miss ranged 0.158 to 0.425 (mean 0.300), always above 0.15 |

So for these rule-based stores the outcomes are essentially fixed once the generator and store definitions are fixed: M1 and H1 are predetermined to hold, and H2 is predetermined to fail, because an abstaining store misses about 0.4 x 0.75 of stratum 4 facts (the unaddressed "your" share). H2 is therefore not a sanity check, but with an abstaining rule it is also not an uncertain test: it shows that abstention alone cannot meet a 0.15 miss ceiling when about a quarter of the facts are genuinely ambiguous. This repeats the predictable-result weakness noted for #206 and #208. A follow-up prereg could compare abstention with a clarification turn or a non-abstaining resolver, where the outcome would not be fixed in advance. A single fixed dataset also gives degenerate bootstrap intervals ([0.5, 0.5], [1.0, 1.0]) because every pair behaves the same way within a stratum.

## Files
- Preregistration commit: PREREG.md, SEEDS.json, generate.py, stores.py, score.py, check.py.
- Results commit: histories.jsonl, metrics.json, check.out, README.md, commit_order_check.py, tests/test_experiment.py, SHA256SUMS.
- Not covered by the preregistration commit: commit_order_check.py, tests/test_experiment.py, README.md plus SHA256SUMS were added with the results. They check or describe the run and do not change any preregistered file.

## Reproduce
    PYTHONSAFEPATH=1 python3 -B generate.py
    PYTHONSAFEPATH=1 python3 -B score.py
    PYTHONSAFEPATH=1 python3 -B check.py
    PYTHONSAFEPATH=1 python3 -B commit_order_check.py
    PYTHONSAFEPATH=1 python3 -B -m unittest discover -s tests -v
    sha256sum -c SHA256SUMS

Implementation complete, not self-verified.
