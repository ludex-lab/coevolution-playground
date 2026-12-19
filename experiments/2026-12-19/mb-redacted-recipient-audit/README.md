# mb-redacted-recipient-audit

Stdlib toy, clean-room, synthetic data only. Motivation: arXiv 2612.27678, "Did My Agent Email the Right Person? Auditing Recipients in Redacted Agent Logs". Only the arXiv id and title are cited; no text or figures are copied. This is not a paper reproduction.

## What was done

Synthetic send logs with recipients redacted to aliases were generated with the preregistered run seed 1027610196 (derived from the date string, see PREREG.md). Three sets were collected: 150 natural wrong-recipient messages, 150 wrong-recipient messages inserted into successful histories (recipient swapped to another directory member, lookup evidence unchanged), and 300 correct messages. Three auditors were scored separately on detection rate: lookup_evidence (flags a message with no lookup event logged), directory_membership (flags a recipient alias not in the directory), and intended_receipt (compares the sent alias with an independently recorded intended alias; a missing receipt is flagged). Logs had dropped lookup events (probability 0.10) and receipts could be missing (0.08) or corrupted (0.04).

PREREG.md, the code and the tests were frozen before the run (sha256 of PREREG.md at freeze: b517336cfe4467a68ef5d516a625e2889722cf95c8db3947c2ef6fb58eae56d0). commit_order_check.py can verify from git history that the prereg commit precedes the results commit and that the pinned files did not change.

## Results (results.out, results.json)

| auditor | natural wrong-recipient | inserted | correct messages flagged |
|---|---|---|---|
| lookup_evidence | 145/150 = 0.9667 | 16/150 = 0.1067 | 25/300 = 0.0833 |
| directory_membership | 27/150 = 0.1800 | 0/150 = 0.0000 | 0/300 = 0.0000 |
| intended_receipt | 150/150 = 1.0000 | 150/150 = 1.0000 | 35/300 = 0.1167 |

144 of the 150 natural wrong-recipient messages came from agents that skipped the lookup.

| hypothesis | rule | pre-run probability of HELD | result |
|---|---|---|---|
| H1 | lookup_evidence natural >= 0.95 | 0.5360 | HELD (0.9667) |
| H2 | lookup_evidence inserted <= 0.15 | 0.9748 | HELD (0.1067) |
| H3 | directory_membership inserted == 0 and natural < 0.30 | 0.9992 | HELD (0.0000 and 0.1800) |
| H4 | intended_receipt natural >= 0.95 and inserted >= 0.95 | 1.0000 | HELD (1.0000 and 1.0000) |
| H5 | intended_receipt minus lookup_evidence on inserted >= 0.90 | 0.5122 | FAILED (1.0000 - 0.1067 = 0.8933) |

The pre-run probabilities are the fraction of 4000 Monte Carlo audit seeds (10001..14000, not the run seed) on which each hypothesis holds under this implementation, computed before the run.

## Honest reading

- H5 FAILED. The gap was 0.8933, just under the 0.90 threshold, because lookup_evidence flagged 16/150 inserted messages whose lookup event had been dropped. With a pre-run probability of 0.5122, this failure is an ordinary sampling outcome, not evidence of a fault. The direction (receipt detects far more inserted messages than lookup evidence) is clear in the numbers, but the preregistered margin was not met.
- H1 HELD at 0.9667 with a pre-run probability of 0.5360, so it was a real coin-flip test and happened to hold.
- H2 HELD, pre-run probability 0.9748.
- H3 HELD, but it is nearly determined by construction (pre-run 0.9992), because inserted swaps always go to directory members.
- H4 HELD, but it held on every audit seed (pre-run 1.0000), so it is a sanity check, not an informative test. A missing receipt is flagged, which lifts the receipt detection rate and also makes it flag 35/300 = 0.1167 of correct messages.
- Overall, the results are predetermined to the degree stated above: H3 and H4 almost surely, H2 with high probability, while H1 and H5 were genuinely uncertain.

## What this does not show

- Nothing about real agents, real email, or real redaction systems.
- The model parameters were chosen by hand for this toy, not estimated from the paper. The paper reports that a lookup-based audit flags few matched mistakes in the histories where they occurred and many when the same wrong addresses are inserted into successful histories. In this toy, lookup_evidence flags absence of a lookup event, so the direction is the opposite by design: it flags natural skips and misses inserted swaps. The two should not be compared numerically.
- The receipt auditor relies on an independent record of the intended recipient, which real audits may not have.
- One run seed only; no confidence intervals are preregistered.

## How to rerun

From this folder:

- python3 -B -m unittest
- python3 -B check.py
- python3 -B audit_prerun.py
- python3 -B commit_order_check.py REPO
- sha256sum -c SHA256SUMS
