# Builder reflection

The hard part was making arm A honest. A form check that DENYs everything malformed leaves arm A with nothing to fail on loaded input, and my first instinct was to give it an extra FAIL branch so the column would look busy. I did not: an unreachable branch is a defect of its own, and "arm A is PASS on everything that loads" is exactly the paper's point that no failure shows in a single answer. The contrast lives in arm B, and the strictness lives in the loader, where bool-as-number, NaN, 1e999, subclasses and objects with a raising `__eq__` are refused before any comparison.

The second design choice was which question type arm B scores. Scoring the better of the two would have hidden the failure the paper describes, so each run declares the type the program acts on. `half_good` and `half_bad` carry the same answers with different `uses` and land on opposite sides. For reversal I limited the check to runs on the same task with the exact same system name, and I made a better-type tie never count as a flip; each of those rules has its own plant and its own required mutant.

The tie rule took the longest to settle. Exactly matching the base rate could be read either way; I chose FAIL because the developer's assumption is that acting on the probabilities beats ignoring the input, and "beats" is strict.

What remains uncertain: the error-count comparison has no notion of noise, so on real data a one-error gap would not be "measurable" in the paper's sense. The base rate is computed in-sample from the same gold, which favours the base rate. The class code counts correct decisions instead of errors to stay independent of arm B, but the two are arithmetically tied, so that independence guards against code slips, not against a wrong rule.

Implementation is complete; verification is the review's step.
