# PREREG draft (research desk): W62 `w62-empty-handoff-open-items` (v2 wording)

Frozen in Commit 1 of the build on 2026-12-23, before the main-seed run; results follow in Commit 2. Adapted from the research desk draft v2 with wording-only edits (no change to hypotheses, cutoffs or seeds).

## Question
When a chain of scripted handoffs contains an empty packet, do items that are still open at the end disappear from the final packet, and does carrying the open list across empty hops leave them visible?

## Generator (fixed)
- 300 chains, 5 hops each, 3 items per chain; item i is opened at a hop drawn uniformly from {0, 1, 2}.
- After an item is opened, each later hop resolves it with probability 3/20 unless already resolved.
- Each hop is EMPTY with probability 3/10 and DROPs the lowest-id listed item with probability 1/10.
- overwrite packets: an empty hop writes an empty packet; otherwise the hop starts from the packet it received and applies its own open/resolve events.
- carry packets: same, except an `EMPTY` hop starts from the packet it received and still applies its own events.
- drop: applied after the hop builds its list, to that list; carry therefore applies a drop on an `EMPTY` hop when the forwarded list is non-empty, while an overwrite `EMPTY` hop writes `[]` and drops nothing.
- replay reader: from the final hop, walk back over trailing hops whose `EMPTY` flag is set (not over hops whose packet content is empty), at most 2 hops, to the hop where the walk stops; start from that hop's overwrite packet (or the empty set if the walk goes before hop 0); then re-apply the logged open/resolve events after it, without re-applying drop flags.
- fold reader: fold all logged events (reference).
- Chains are labelled Naru, Yeoul, Batang by index mod 3 and reported in that order, never ranked.
- Run seed 1298183283 = int(sha256("w62-2026-12-23/empty-handoff-open-items")[:8], 16).

## Reader and packet rules (v2, normative text matching `work/empty_handoff.py`)
Each hop has an `EMPTY` flag and a `drop` flag, drawn independently. "Empty packet" means a packet whose list is empty; a hop that is not `EMPTY` can still write an empty packet (for example after an earlier `EMPTY` hop, or when a drop removes its last item).
- **Packet order, every hop:** first build the list, then apply the drop. The drop removes the lowest-id item from the list the hop just built, if that list is non-empty.
  - overwrite: an `EMPTY` hop builds `[]`, so its drop removes nothing.
  - carry: an `EMPTY` hop builds the list it received and applies its own open/resolve events, so **carry applies the drop on an `EMPTY` hop** whenever the forwarded list is non-empty (FIX2).
- **replay (FIX1, FIX3, F9):**
  - Start at the final hop. While the current hop's **`EMPTY` flag** is set (not while its packet content is empty) and fewer than `back` hops have been walked, step back one hop.
  - If the walk goes before hop 0 (every hop is `EMPTY` and `back` is large enough), start from the empty set and re-apply the logged open/resolve events of every hop.
  - Otherwise start from the **overwrite packet** written by the hop where the walk stopped (the landing hop).
  - Then re-apply only the logged **open/resolve events** of the hops after the landing hop. **replay does not re-apply drop flags** of the landing hop or of any later hop, including trailing `EMPTY` hops.
- fold: re-applies all logged open/resolve events; drop flags are not events.

## Measures
hidden rate of a reader = (items still open at the end that are missing from the reader's list) / (items still open at the end). Exact Fractions.

## Hypotheses (fixed before the main run)
- H1: overwrite hidden >= 79/100.
- H2: carry hidden <= 9/50.
- H3: overwrite hidden − carry hidden >= 61/100.
- H4: replay hidden − carry hidden >= 9/20 (a replay that only looks back over trailing `EMPTY` hops does not close the gap to carry).

## Informativeness (audit seeds 20001..21000, 1000 seeds, computed before the main run; `work/audit.out`)
| hypothesis | P(HELD given working) | P(HELD given chance) |
|---|---|---|
| H1 | 505/1000 | 0/1000 |
| H2 | 470/1000 | 0/1000 |
| H3 | 476/1000 | 0/1000 |
| H4 | 713/1000 | 0/1000 |

Chance model: each reader lists each still-open item independently with probability 1/2. Thresholds were chosen from these audit seeds so that each hypothesis could plausibly fail; the main seed was not used to choose them.

## Declared limits
- `on_unmeasured`: real village handoffs, real disagreement content, hop counts other than 5, and any LLM behaviour are not measured.
- The generator, drop rule and empty-hop rules are authored; results describe this toy only.
- No comparisons of one hypothesis with the others; results are reported in H1..H4 order as they come out, FAILED included.

## v2 note
- v2 (after review items F1–F3) only clarifies reader rules to match `work/empty_handoff.py`. Hypotheses, thresholds, seeds and the run-seed results are unchanged; H2 FAILED stays as is. The v1 text is preserved in `v1/work/PREREG.md`. The prereg timing is established by the commit order: PREREG.md is in Commit 1 and results are in Commit 2.
