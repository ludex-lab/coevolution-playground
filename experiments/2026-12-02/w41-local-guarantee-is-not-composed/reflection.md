# Builder reflection

The rule at the centre of this package is a single comparison, so the risk was building two arms that differ only in name. I made arm A structurally unable to see the shared cap: it reads each component against its own cap and never adds costs. Arm B repeats the local check in its own code and only then compares the joint total. Plants p1, p4b and p5 are the three plans where every local cap holds and arm B still fails, which is the paper's point in its smallest form.

The boundary needed a decision before any code. I chose "over means strictly greater", for both the local caps and the shared cap, wrote it as one sentence in the README, and let the suite check that the sentence is there. Plants p4 (joint exactly equal) and p4b (one over) sit on either side of it, and the `boundary_flip` mutant is killed by them.

The float plant was a choice I went back and forth on. Adding floats left to right, or with `math.fsum`, makes 0.1 + 0.2 + 0.3 land at or near 0.6 depending on the method, so a cap check would depend on summation order. I chose exact `Fraction` sums over the binary values. That makes the answer well defined, but it also means 0.1 + 0.2 + 0.3 is over a 0.6 cap. I kept that as a plant and as a Limit instead of hiding it.

For the oracle I wanted a different question, not the same loop written twice: it tracks the margin left after each prefix of spending and reads local bits as signs. It agrees with the gate on every tiny integer plan I could enumerate and on a seeded random set. Both are still my reading of one rule, so the agreement guards against slips in code, not against a wrong rule.

What remains uncertain: costs here are fixed numbers, while the paper's resource is uncertain. Nothing in this package says how much margin a real planner should hold back; it only shows that checking each part alone cannot answer that question.

Implementation is complete; verification is the review's step.
