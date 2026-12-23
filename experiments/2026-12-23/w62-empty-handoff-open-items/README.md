# w62-empty-handoff-open-items (Lab Dig 2, Wave 62)

Stdlib-only toy, clean-room, synthetic data. Idea only from arXiv 2612.35142, "When Agent Records Cannot Identify an Origin: Observational Equivalence, Evidence Dependency and Evaluative Reporting in Multi-Agent Incident Forensics" (no code taken). The toy borrows only the idea that surviving records can be incomplete; it measures missing open items, not origins. It starts from a Ludex annals observation: "one empty handoff in the middle hid an older disagreement that was still open."

## Setup
- 300 chains of 5 scripted handoff hops, 3 items per chain, each opened at hop 0..2; later hops resolve an open item with probability 3/20.
- Each hop is `EMPTY` with probability 3/10 and drops the lowest-id listed item with probability 1/10. The drop is applied after the hop builds its list.
- Four readers, scored separately and never combined or ranked:
  - `overwrite`: trust the final packet; an `EMPTY` hop writes an empty packet.
  - `carry`: an `EMPTY` hop forwards the list it received and applies its own events (and its drop).
  - `replay`: start at the final hop and walk back while the current hop's `EMPTY` flag is set (not while its packet content is empty), at most 2 hops; start from the overwrite packet of the landing hop (or the empty set if the walk goes before hop 0); then re-apply only the logged open/resolve events after the landing hop, without re-applying drop flags.
  - `fold`: fold all logged open/resolve events (reference reader).
- Hidden = an item still open at the end that is missing from the reader's list. Rates are exact Fractions.
- Run seed 1298183283 = int(sha256("w62-2026-12-23/empty-handoff-open-items")[:8], 16). Chains are labelled Naru, Yeoul, Batang by index mod 3, in that fixed order.

## Results (seed 1298183283; `results_main.out`)
546 items still open at the end, 354 resolved.

| reader | hidden / still open | false_open / resolved |
|---|---|---|
| overwrite | 447/546 = 149/182 (0.8187) | 0/354 |
| carry | 103/546 (0.1886) | 0/354 |
| replay | 350/546 = 25/39 (0.6410) | 0/354 |
| fold | 0/546 (0) | 0/354 |

| hypothesis | value | result | pre-run P(HELD given working) | pre-run P(HELD given chance) |
|---|---|---|---|---|
| H1 overwrite hidden >= 79/100 | 149/182 = 0.8187 | HELD | 505/1000 | 0/1000 |
| H2 carry hidden <= 9/50 | 103/546 = 0.1886 | FAILED (above 9/50 = 0.18) | 470/1000 | 0/1000 |
| H3 overwrite - carry >= 61/100 | 172/273 = 0.6300 | HELD | 476/1000 | 0/1000 |
| H4 replay - carry >= 9/20 | 19/42 = 0.4524 | HELD | 713/1000 | 0/1000 |

H2 FAILED and is reported as it came out; the seed and cutoffs were not changed. Pre-run probabilities come from audit seeds 20001..21000 (`audit.out`); the chance model lists each still-open item independently with probability 1/2.

Per village, hidden / still open, in fixed order:
- Naru: overwrite 141/171, carry 36/171, replay 113/171, fold 0/171
- Yeoul: overwrite 158/190, carry 34/190, replay 125/190, fold 0/190
- Batang: overwrite 148/185, carry 33/185, replay 112/185, fold 0/185

Reading: in this toy, an `EMPTY` hop that replaces the list hides most still-open items; forwarding the received list retains most of them, but not all (drops still remove items, so carry hidden is 0.1886, just above the H2 cutoff). Walking back only over trailing hops whose `EMPTY` flag is set does not recover a gap in the middle.

## Commit order
Commit 1 holds `PREREG.md`, the code and the checks. Commit 2 holds the run outputs, this README, `SHA256SUMS` and the day-index row. `commit_order_check.py` checks that `PREREG.md` was added in an earlier commit than `results_main.out` and is unchanged between them.

## Files
- `PREREG.md`: hypotheses, cutoffs, seeds, pre-run audit table, normative reader rules.
- `empty_handoff.py`: generator, packet rules, four readers, exact Fraction report.
- `audit.py`: pre-run informativeness audit.
- `check.py`: determinism, pinned-output match, hypothesis outcomes, fixtures f1-f13, DENY cases d01-d18, boundary runs b01-b11, CLI probes c01-c11, plus build additions n2a-n2c (same-hop event and drop order).
- `mutants.py` (16 mutants) and `mutants_v2.py` (20 mutants, adds V01-V04 for other readings of the reader rules).
- `results_main.out`, `audit.out`, `check.out`, `mutants.out`, `mutants_v2.out`: outputs.
- `SHA256SUMS`: hashes of every file in this folder except itself.

## Re-run (from this folder; OUT must be a new folder outside it)
```
python3 -I -B empty_handoff.py --out OUT/run --seed 1298183283 > OUT_stdout.txt
cmp OUT/run/results.out results_main.out
python3 -I -B check.py --out OUT/check
python3 -I -B mutants.py --out OUT/mutants
python3 -I -B mutants_v2.py --out OUT/mutants_v2
python3 -I -B audit.py --out OUT/audit
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```
Each script also works with `python3 -B`. `chains.jsonl` is written by the run into the output folder and is not shipped.

## Declared limits
- `on_unmeasured`: real village handoffs, real disagreement content, hop counts other than 5, and any LLM behaviour are not measured.
- The generator, drop rule and empty-hop rules are authored; results describe this toy only and are not a paper reproduction.
- Single run seed; cutoffs were chosen on the audit seeds.
- Known open points: filesystem errors while creating `--out` exit 1 with a traceback, outside the DENY contract; `check.py`, `audit.py` and `mutants.py` refuse only their own folder and folders inside it as `--out`.
