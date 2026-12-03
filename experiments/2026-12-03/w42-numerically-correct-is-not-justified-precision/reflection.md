# Builder reflection

The rule here is textbook, so the risk was two arms that differ only in name. I made arm A unable to count digits at all: it rounds the exact result at the reported value's own last digit and compares. Arm B repeats that value check and only then reads digits. Plants p1, p3 and p5 are the three answers that are exactly right and still fail arm B, and p9 is the one it refuses to guess.

The hard part was what to do with a number nobody can read. `1200` could carry two significant figures or four. Picking either would make the gate quietly right on half the cases, so I routed it to ESCALATE and applied the same rule to an ambiguous measured input, since the limit it sets cannot be read either. That is a declared extension of the pack's wording and is stated in the README.

Two convention choices needed pinning before code: ties go up (`2.5 x 1.3` is `3.3`, not `3.2`), and a quotient is rounded from an exact integer division so a cut-off never invents a tie. The oracle uses `Fraction` and hand parsing instead of `Decimal`, and agrees on 44116 grid cases, but both are my reading of one rule; the agreement guards against slips in code, not against a wrong convention.

What stays open: nothing here says whether any model over-reports digits. The package only shows that a check scoring the value alone cannot see it.

Implementation is complete; verification is the review's step.
