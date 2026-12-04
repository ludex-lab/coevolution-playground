# Builder reflection

The design question was where a rule lives. I put every rule in one function that names the rule a move breaks, and built the legal-move list from it, so a scripted player and an explicit fixture move face exactly the same check. That is why the draughts-style jump shows up as `REJECTED jump_over_opponent` in a planted session rather than as a missing line in a list.

The declared reading has a sharp consequence: with a full board the only legal openings are the four self-jumps. I checked that first, because if the opening were wrong every later transcript would be confidently wrong too. The demo game then shows the reading's character: an early burst of captures and a long two-piece chase at the end.

The other choice was what an expiry means. A paused game is HOLD with no move played and no winner, and the cap is HOLD for the same reason. The mutant runner is a different clock with a different answer (DENY), so the timeout check takes the accepted values as an argument instead of hard-coding one.

What stays open: the reading itself. Fig. 106 is not legible, so balance, game length and whether captures were compulsory in practice are not measured here.

Practical Ludex line: when Batang shows a game of 고누, put the 1895 sentence and the declared reading side by side, and say that on a full board every first move is a capture over one's own piece.

Implementation is complete; verification is the review's step.
