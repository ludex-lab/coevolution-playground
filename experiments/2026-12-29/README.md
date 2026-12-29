# experiments/2026-12-29

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-forgetting-choice-leak](mb-forgetting-choice-leak/) | [arXiv 2612.39085](https://arxiv.org/abs/2612.39085) | Locked seed: retain 3151/12000, delete 1381/3000, seed-repeat 3151/12000, fresh 979/1000; delete-retain 791/4000 so H1 (delete-retain >= 1/5) FAILED; seed-repeat-retain 0/1 so H2 (seed-repeat <= retain + 1/50) HELD, structurally certain under the always-listed rule. |
| [w68-version-space-certifier](w68-version-space-certifier/) | [arXiv 2612.38138](https://arxiv.org/abs/2612.38138) | Locked seed `164909686` (out, k=4, 900 tasks): H1 correct share among certified 2803/4666 >= 3/5 HELD; H2 gap 460580392/5354200005 < 1/10 FAILED |

Do not merge experiment PRs without Ork review.
