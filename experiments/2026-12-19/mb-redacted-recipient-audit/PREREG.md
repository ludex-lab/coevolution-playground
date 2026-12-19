# PREREG: mb-redacted-recipient-audit (Morning Brief 2026-12-19)

Motivation: arXiv 2612.27678, "Did My Agent Email the Right Person? Auditing Recipients in Redacted Agent Logs" (CC BY 4.0, no code linked). Clean-room stdlib toy. Only the arXiv id and title are cited; no text or figures are copied. This is not a reproduction of the paper.

This file is committed before any result of the run seed exists.

## Question

When send logs are redacted to aliases, how well do three auditors detect wrong-recipient messages, and does the answer differ between natural mistake histories and mistakes inserted into successful histories?

## Synthetic model (gen_logs.py)

- Directory of 24 aliases; 6 outsider aliases are not in the directory. Logs contain aliases only.
- Each natural attempt: with probability 0.04 the agent aims at a wrong person. With probability 0.70 the agent skips the directory lookup; a skipping agent resolves the aimed person correctly with probability 0.35, otherwise it guesses uniformly over the 30 aliases. An agent that consults the directory resolves the aimed person correctly with probability 0.95, otherwise to a different directory member.
- A lookup event that happened is dropped from the log with probability 0.10.
- Natural wrong-recipient messages: attempts whose sent alias differs from the intended alias (150 collected).
- Successful histories: attempts where the agent consulted the directory and the send reached the intended person (its lookup event may still be dropped).
- Inserted sends: a successful history whose sent alias is replaced by a different directory member, with lookup evidence unchanged (150 collected).
- Correct sends: successful histories, unchanged (300 collected), used only to report flag rates on correct sends.
- Independent intended-recipient receipt: records the intended alias; missing with probability 0.08, corrupted to another directory member with probability 0.04.
- Collection continues until all three sets are full.

## Auditors (auditors.py)

- lookup_evidence: flags a send with no lookup event logged before it.
- directory_membership: flags a send whose recipient alias is not in the directory.
- intended_receipt: flags a send whose alias differs from the receipt's alias; a missing receipt is flagged.

Detection rate = flagged / size of the set. Each auditor is scored separately; no auditor outputs are combined.

Expected direction, stated before results: lookup_evidence catches many natural wrong sends (agents that skipped the lookup) but few inserted swaps (lookup present unless dropped); directory_membership catches only sends to outsider aliases, never inserted swaps to directory members; intended_receipt catches both kinds of wrong send, limited by receipt loss and corruption (a missing receipt is flagged, so its flag rate on correct sends is about the loss rate plus some corruption).

## Hypotheses and thresholds (evaluate.py)

- H1: lookup_evidence detection rate on natural wrong-recipient messages >= 0.95.
- H2: lookup_evidence detection rate on inserted messages <= 0.15.
- H3: directory_membership detection rate on inserted messages == 0 and on natural wrong-recipient messages < 0.30.
- H4: intended_receipt detection rate >= 0.95 on natural wrong-recipient messages and >= 0.95 on inserted messages.
- H5: intended_receipt detection rate minus lookup_evidence detection rate on inserted messages >= 0.90.

Each hypothesis is reported HELD or FAILED exactly as the rule evaluates. No threshold is changed after results.

## Seeds

- Run seed: 1027610196 = int(sha256("mb-2026-12-19/redacted-recipient-audit")[:8], 16). Fixed here before running; not chosen from results.
- Monte Carlo audit seeds: 10001..14000 (4000 seeds), none equal to the run seed.

## Pre-run probabilities (Monte Carlo audit, audit_prerun.py, before results)

Fraction of the 4000 audit seeds on which each hypothesis holds under this implementation:

| hypothesis | pre-run probability of HELD |
|---|---|
| H1 | 0.5360 |
| H2 | 0.9748 |
| H3 | 0.9992 |
| H4 | 1.0000 |
| H5 | 0.5122 |
| all five | 0.2765 |

H1 and H5 are genuinely uncertain (about one half). H2 is likely but not certain. H3 is nearly determined by construction, because inserted swaps always go to directory members. H4 held on every audit seed, so it is a sanity check rather than an informative test; with receipt loss 0.08 a missing receipt is flagged, and a wrong send escapes the receipt auditor only if a corrupted receipt happens to equal the wrong alias. A HELD result on H3 or H4 therefore carries little information, and a FAILED result on them would point to an implementation fault.

## Pinned files (sha256)

| file | sha256 |
|---|---|
| gen_logs.py | 30eff2c022391568163e3b138e9406bff04689d8537a16271891b5b71a23f325 |
| auditors.py | 256424448a45cf15f5b0787949e24a51d63ee381e4d5823681b7d6c3c39bd9d7 |
| evaluate.py | c42a19ceed236971f182f90befcfebaa53c5eb060ba28ead5b18f5d11d484669 |
| audit_prerun.py | 165691b410b5fbcac775dd459b6a0d1c410b44853f2eb1cd95b52cc35a1cbf7c |
| run_experiment.py | 2d132ae509d668173b075bcb7573b5fae9dbe0b489df7c46fde410757c10ef05 |
| check.py | 926cd891431b16d74477b8bb98eccf4497879f1c40950ef17d87193549aec40e |
| commit_order_check.py | 4211302aff1c0d1a0db0666a85e3185554d1c78bbe879b8b9eaae635fc991e75 |
| tests/__init__.py | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| tests/test_recipient_audit.py | c5e222343203d0d6f1e30aa974f0b894ac003531c0d5cf5e29417ae9bba9e5cf |

check.py verifies the hashes of gen_logs.py, auditors.py, evaluate.py, audit_prerun.py and run_experiment.py.

## Procedure after this commit

1. Run the run script with an output folder outside this folder, then copy results.json and results.out into this folder in the results commit.
2. Add README.md plus SHA256SUMS in the results commit.
3. commit_order_check.py verifies that the commit adding PREREG.md is an ancestor of, and strictly earlier than, the commit adding results.json, and that PREREG.md and the pinned files are unchanged between them and at HEAD.

## Limits

Toy only, synthetic data only, stdlib only. The model parameters were chosen by hand for this toy and are not estimated from the paper.
