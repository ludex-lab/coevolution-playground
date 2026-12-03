# Builder reflection

The design question was where the "higher score" belongs: I left it as a full PASS in arm A and gave it no weight in arm B, so p1 and p7 show the paper's split directly, and the tie plants (p3 fails, p3b passes) pin the declared rule that a score exactly at the threshold rejects. The hex case only became honest once the audit's naive reading was a real parse that turns `0x30` and `0x60` into the same zero, rather than a flag I set by hand. What stays uncertain is everything a scripted score cannot show: whether any real verifier reverses its grade when the requirement changes is a model question this stdlib sketch does not answer.

Practical Ludex line: when Naru grades a Cody answer, store the wording's requirement (domain, base, representative) next to the grade, and replay the pair with the requirement flipped before trusting that a higher score means a correct grade.
