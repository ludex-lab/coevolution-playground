# w68-version-space-certifier

A clean-room stdlib certifier. It retains every grammar program consistent with the demonstrations and returns CERTIFIED with the agreed output only when the version space is non-empty and all survivors agree on the target. Otherwise it returns HOLD, either because the survivors disagree or because the version space is empty. The oracle never receives the true rule or the regime.

Idea only, from [arXiv 2612.38138](https://arxiv.org/abs/2612.38138), licence CC BY 4.0. This is not a reproduction, and no figure from the paper is used as a result.

The scored question: when the true rule is outside the grammar (regime `out`), does unanimous agreement still carry information? PREREG.md fixed regime `out`, k = 4, 900 tasks, H1 (correct share among certified targets >= 3/5), H2 (forced-null expected wrong share on disagreement targets minus wrong share among certified targets >= 1/10), and INCONCLUSIVE if either group has fewer than 100 targets.

Commit 1 (PREREG.md, code, tests, gauntlet, check script): `d25558a2ad1bfb3fabc47191eb2e06ad105536e4`. The digest of PREREG.md is `28dd022886ab9b2ef8d53d137d5fd203d68811a058691daea19ec8debc01487d`, which gives locked seed 164909686.

## Commands

Scored run (writes demo.out and results.json into a new folder):

    python3 -I -B vs_certifier.py --seed 164909686 --tasks 900 --k 4 --regime out --out NEW_FOLDER

The same command without `--out NEW_FOLDER` prints the demo to stdout only.

    python3 -I -B -m unittest
    python3 -I -B mutant_gauntlet.py
    python3 -I -B commit_order_check.py
    sha256sum -c SHA256SUMS

## Results (locked seed 164909686, regime out, k = 4, 900 tasks)

10800 targets: 4666 certified (2803 correct, 1863 wrong), 6134 HOLD (2160 empty version space, 3974 disagreement).

- H1: correct share among certified targets 2803/4666 (about 0.6007), threshold 3/5. Verdict: HELD, by a margin of 17/23330.
- H2: 2227483/4589970 (about 0.4853) minus 1863/4666 (about 0.3993) = 460580392/5354200005 (about 0.0860), threshold 1/10. Verdict: FAILED.

Report-only baselines, on the same certified targets:

- Nearest demonstration copy, expected accuracy: 8375/13998 (about 0.5983).
- Most frequent demonstration label, expected accuracy: 2289/4666 (about 0.4906).

Per polarity:

| polarity | tasks | certified | disagreement | correct share among certified | certified wrong share | forced-null disagreement wrong share | H2 gap | nearest copy | most frequent label |
|---|---|---|---|---|---|---|---|---|---|
| base | 450 | 2144 | 2392 | 715/1072 | 357/1072 | 746027/1578720 | 14758619/105774240 | 8195/12864 | 541/1072 |
| negated | 450 | 2522 | 1582 | 1373/2522 | 1149/2522 | 3687743/7308840 | 451315343/9216447240 | 8555/15132 | 1207/2522 |

## Scope

Conclusions are limited to this one rule shape. The H1 verdict of HELD does not show superiority over simple fitted predictors such as the two report-only baselines; the nearest demonstration copy reaches 8375/13998 on the same certified targets, close to the correct share among certified targets, 2803/4666. H2 compares two disjoint target sets, certified targets versus disagreement targets. The H2 verdict FAILED is reported as observed; no threshold was changed.

Implementation complete, not self-verified.
