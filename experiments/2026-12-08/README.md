# experiments/2026-12-08

- [w47-stopped-state-vs-completion-only](w47-stopped-state-vs-completion-only/): two scorers over the same synthetic run traces, completion-only (a passing submit by step k) and stopped-state (the workspace at step min(k, last step)), report each scorer's winner per k and WINNER_FLIP when they differ (a tie is reported as TIE, never as a flip), refuse a workspace that changes after a submit with DENY frozen_violated, and flag exactly the tasks where a read-off from long runs differs from runs that really stopped at k, all on invented agents (idea only from arXiv [2612.06816](https://arxiv.org/abs/2612.06816), *Same Runs, Different Winner: Step-Limit Leaderboards Can Pick the Wrong Coding Agent*, CC BY 4.0; not a reproduction)

Do not merge experiment PRs without Ork review.
