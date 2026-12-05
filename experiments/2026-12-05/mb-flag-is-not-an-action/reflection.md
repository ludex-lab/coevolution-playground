# Builder reflection

The design question was where a malformed row should land, and I made it HOLD for that row only, so one unreadable step never turns a whole file into DENY and never counts as a pass or a fail. The ratio was the other choice that mattered: it is taken over rows that were flagged correctly, so a missing flag or a HOLD row cannot lower or raise it, and an empty denominator is reported as undefined rather than zero. What stays uncertain is everything the three enum values hide: whether a real agent's words and steps map onto trust, distrust, use, halt and requery this cleanly is not something a stdlib sketch can say.

Practical Ludex line: when a village agent writes that a lookup looks wrong, read the very next step before crediting the warning; a warning followed by the same value in the next calculation is a miss, and a warning followed by a stop or a fresh query is the only kind that counts.
