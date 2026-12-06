# Builder reflection

The hard part was deciding what arm B may claim. It can show that the judge gives a different verdict on the same content in another script, and then it must stay silent about the model; it cannot show that the answer did not change. So the result names the judge (`JUDGE_SCRIPT_UNSTABLE`) instead of guessing at the model, and `ANSWER_CHANGED` is reported only after the judge has passed the re-encoding check on that very answer. The other choice was the mapping: renaming characters by Unicode name is crude, but it is exact, reversible and testable, and characters with no counterpart are counted and marked PARTIAL instead of being silently dropped.

Assumptions: Unicode names of the basic Devanagari and Bengali letters used here are stable across Python versions; a toy whole-token judge is enough to show the failure shape. Open risk: on real text the mapping and the judge are both much weaker than they look on eight sentences, and a single re-encoding direction cannot say which script the judge reads badly.

Practical Ludex line: when a village evaluation score moves after a format or script change, run the judge on the old answer in the new format first; if the judge disagrees with itself, report the judge, not the agent.
