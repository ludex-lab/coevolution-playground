# Builder reflection

The design question was what to do with a missing record, and I made `null` behave exactly like a negative one in arm B, so a tool that stays silent can only produce HOLD and never a closure. Plant (iv) was the honest test: its report and coverage fields equal those of the real repair field by field, so the only thing that can stop arm B from closing it is identity tracking, which is why it gets REOPEN rather than a hand-set flag. What stays uncertain is everything the authored booleans hide: whether real scanners and history tools emit these records reliably is a question this stdlib sketch does not answer.

Practical Ludex line: when Naru reviews a Cody change and a warning disappears, leave the warning open until Cody's scan shows the file was selected, the run finished, no filter hid it and the warning's identity is gone; otherwise mark it HOLD for a source check.
