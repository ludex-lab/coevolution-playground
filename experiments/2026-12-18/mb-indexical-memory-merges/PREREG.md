# Preregistration: indexical memory-merge toy (context-dependent reference in agent memory)

Source idea: arXiv 2612.25673, "My Mom Is Not Your Mom: Measuring False Merges of Context-Dependent Reference in Agent Memory"
(paper CC BY 4.0; linked code Apache 2.0, linked data CC BY 4.0).
Clean-room stdlib toy on synthetic data only. It is not a reproduction of the paper. No paper code, no paper data and
no model memory system is used. The paired relative-vs-explicit design is taken from the paper's idea; the strata,
stores, metrics and thresholds below are our own preregistration elements.

This file, SEEDS.json, generate.py, stores.py, score.py and check.py are committed together in the preregistration
commit, before any history, metric or result file exists in the repository.

## Question
When speakers refer to people with context-dependent expressions ("my brother", "your brother", "our brother")
instead of explicit names ("Kira's brother"), do simple memory stores merge or misfile facts across speakers, and
does context scoping (quote attribution, @addressee tags, abstaining on ambiguous turns) remove those errors?

## Synthetic design (SEEDS.json, committed here)
- data_seed 20261218, bootstrap_seed 81218, power_seed 51218.
- 4 strata x 30 paired histories = 120 pairs, 4 facts per pair. Each pair has a 'relative' variant and an 'explicit'
  variant with identical ground-truth (owner, relation) -> value facts and identical retrieval probes.
- Stratum 1 direct_first_person: two speakers; each states facts about their own relatives with "my <relation>".
  Both speakers use the same relations with different values.
- Stratum 2 reciprocal_second_person: two speakers alternate; each turn addresses the other speaker with
  "your <relation>" about the other speaker's relative.
- Stratum 3 quoted_relayed_speech: the turn speaker relays the other speaker's words in a direct quote,
  '<A>: <B> told me, "my <relation>'s favorite thing is <value>."'. The "my" belongs to the quoted speaker <B>.
- Stratum 4 group_chat_ambiguous: a three-speaker room. Three facts are about one speaker's relative and are stated
  by another speaker with "your <relation>"; one fact is a shared room fact (owner "room") stated with
  "our <relation>". Each turn independently carries an explicit addressee cue (@Name, or @all for "our") with
  probability 0.6 and omits it with probability 0.4 (stratum4_unaddressed_probability). An unaddressed "your" in a
  three-speaker room does not say which of the two other speakers is meant.
- Explicit variants replace the indexical with "<Name>'s <relation>" (or "the room's <relation>").
- Values are unique within a pair, so an answer can be attributed to exactly one owner.

## Stores (stores.py, committed here)
- phrase_keyed: stores "my"/"your"/"our" facts under the surface relation only, ignoring who the referent is; stores
  explicit "<Name>'s" facts under (name, relation). A later write to the same relation slot replaces the earlier one.
- speaker_only: "my X" -> (turn speaker, X); "your X" -> (last other speaker, or the only other speaker, X);
  "our X" -> (room, X); explicit names as written. It does not parse quoted speech or @addressee cues.
- context_scoped: a quoted "my X" -> (quoted speaker, X); "your X" with @Name -> (Name, X); "your X" without a tag
  -> the only other speaker in a two-speaker room; unaddressed "your X" in a three-speaker room is marked ambiguous
  and the store abstains (no write, no guess); "our X" -> (room, X).

## Metrics (score.py, committed here)
For each pair, variant and store, every probe (owner, relation) is answered and classified as correct,
wrong_speaker (the value of another owner for the same relation), abstain (store refused) or missing (nothing stored).
- false-merge write error rate: share of probes answered with another owner's value for the same relation. In this
  toy it is measured through retrieval and is therefore identical to the wrong-speaker retrieval error rate.
- wrong-speaker retrieval error rate: same count, reported as the retrieval view.
- abstain/missing rate: share of probes answered abstain or missing.
- total retrieval miss rate: wrong-speaker + abstain/missing.
- relative-vs-explicit paired delta: mean over pairs of (relative rate - explicit rate), with a 95% percentile
  paired bootstrap interval over pairs (2000 resamples, bootstrap_seed).

## Criteria
- M1, mechanism sanity check (strata 1-2, 60 pairs): phrase_keyed relative-vs-explicit false-merge write error delta
  >= +0.40 AND wrong-speaker retrieval error delta >= +0.40, and both 95% bootstrap intervals have lower bound > 0.
  M1 is a sanity check, not evidence: by construction phrase_keyed puts both speakers' "my"/"your" facts for the same
  relation in one slot, so one of the two facts per relation is overwritten, which gives a delta of about 0.5.
- H1, quoted-speech failure of naive speaker scoping (stratum 3, 30 pairs): speaker_only relative-vs-explicit
  wrong-speaker retrieval error delta >= +0.25, AND context_scoped reduces the stratum 3 relative wrong-speaker
  retrieval error by >= 0.20 versus speaker_only, with a 95% bootstrap interval that excludes 0.
  H1 is also largely fixed by construction for rule-based stores that follow the store definitions above (the quoted
  "my" is always the quoted speaker's), so H1 holding is weak evidence; it would be informative mainly if it failed.
- H2, three-speaker group-chat ceiling (stratum 4, 30 pairs): context_scoped total retrieval miss rate on the
  relative variant <= 0.15 AND relative-vs-explicit total miss gap <= 0.05.
  H2 is the stress test. Abstaining on an unaddressed "your" avoids a wrong-speaker answer but counts as a miss, so
  the outcome depends on how the abstentions trade against wrong answers. H2 is not a sanity check.
- Each criterion is reported on its own as HELD or FAILED. A FAILED result is reported as it is, with no change to
  the generator, stores or thresholds after results are seen.

## Power and predetermination check (score.py)
score.py regenerates 2000 synthetic datasets with data seeds power_seed + k (k = 0..1999), runs the same stores and
evaluates M1, H1 and H2 on point estimates (without the bootstrap). The share of datasets in which each criterion
holds is written to metrics.json and reported in README.md as the predetermination estimate for rule-based stores
that follow these definitions.

## Files in the preregistration commit (sha256)
| file | sha256 |
|---|---|
| `SEEDS.json` | `179e457aaf2c52e10ec013e85648f85738998b9d99d29378bc0425ee25e58fb9` |
| `generate.py` | `1fc1097462eaa8765aa90b40fcdfb070465ecf63d67a501167edf5ddb885074a` |
| `stores.py` | `d683f0940d6b54f1bc149f3560f045a5e66f071d9c4ba6104c2636669d7c2474` |
| `score.py` | `6626a53c8db89ec9e498f926e406958e4164a22a559898386e48b6de98c84fc8` |
| `check.py` | `222f9f650acf15c8d7328e803fe9325a496e0aa36ab3f659b1ca2ba454d932f7` |

## Reproduce
    PYTHONSAFEPATH=1 python3 -B generate.py
    PYTHONSAFEPATH=1 python3 -B score.py
    PYTHONSAFEPATH=1 python3 -B check.py
    PYTHONSAFEPATH=1 python3 -B commit_order_check.py
    PYTHONSAFEPATH=1 python3 -B -m unittest discover -s tests -v
