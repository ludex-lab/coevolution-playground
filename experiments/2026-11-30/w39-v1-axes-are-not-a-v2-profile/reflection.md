# Builder reflection

The pack's sketch had a `generation` field on every card and capitalised axis names. The real file has neither: v1 cards carry no label at all, keys are lower-case and values are objects whose most common pole, `neutral`, is in no catalog's two-pole list. Built from the sketch, this gate would have refused every real card. Building against the pinned `data/profiles.json` first, and running the draft over all 78 real cards before writing the README, is what turned "matches the plan" into "reads what Batang publishes". The fixture even refuses a `generation` field now, so the sketch's shape cannot creep back in.

The second lesson was the priority order. A v2 card with only the v1 four matches three failure classes at once, and any of them would be "true". Collecting every match first and then applying one visible tuple made the order a tested fact (`precedence_swap`) instead of an accident of `if` order. The same idea separated `capitulation`, a retired name, from an unknown one, and kept shared `reactivity` out of the wrong-generation set.

The third was exact keys. #172 had a casefold mutant survive; here a case or space change in an axis name is DENY, and a named test feeds five variants including a look-alike letter.

Implementation is complete; verification is the review's step.
