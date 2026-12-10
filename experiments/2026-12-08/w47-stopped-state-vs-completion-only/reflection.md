# Builder reflection
The two scorers answer different questions about the same runs: completion-only asks whether the agent said it was done, stopped-state asks what the budget actually bought. On the plant they name different winners from k=30 on, and the tie at k=29 is the case most worth guarding, because a "flip" there would be noise.
The frozen-after-submit rule is what makes completion-only a lower bound, so the tool refuses a trace that breaks it instead of scoring it; a silent score there would make the comparison meaningless.
Assumptions: one trace per task and agent, steps 1..n with no gap, and a run that really stopped at k leaves the state of its last record; the plants model shapes, not any real agent.
Open risk: a read-off from long runs can differ from a real stop for reasons a synthetic trace cannot show, so the read-off check only proves that the comparison is wired, not how often real runs diverge.
Practical line: before trusting a step-limit leaderboard, ask whether it scores what the agent submitted or what the stopped run left, and read the tie rows separately.
