# Builder reflection

- The hard part was not the verdicts but pinning what "retired" means per part (execution, callback, copyback) and which mechanism may touch which part; once written down, arm B and the state-machine oracle agreed on all 2488887 sweep checks on the first run.
- FAIL wins over ESCALATE when one op is plainly open and another hangs on an undeclared key; the PACK did not say this, so it is stated in the README and covered by a test.
- The runner treats a missing probe as RUNNER_ERROR, separate from CRASH, so `probe_unchecked` is killed by a direct unit test of the classifier rather than by luck.
- One paper quote was left out because it contains a house-banned word; the two used quotes carry the claim.
