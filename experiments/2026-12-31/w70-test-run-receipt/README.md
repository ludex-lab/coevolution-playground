# w70-test-run-receipt

Track C toy for Lab Dig 2 Wave 70 (2026-12-31). A test-run receipt (collection status, collected IDs, per-test outcomes, exit code) is compared with a declared-test list extracted separately by static AST parse before the run. A green exit code alone is not treated as evidence that the declared tests ran.

## Files

- PREREG.md: preregistration, fixed before the locked run.
- PACK.md and DONE-WHEN.md: revised copies of the research pack made for this build.
- run_receipt.py: judges declared.json against receipts.json.
- real_run_harness.py: locked run, dev run, and finish step.
- test_run_receipt.py: unit tests, including the 12 mutant checks.
- commit_order_check.py: checks the commit-1 and commit-2 states without git.
- declared.json, receipts.json, ground_truth.json and results.json: locked-run outputs.
- RESULTS.md: locked-run report. SHA256SUMS lists the digest of every other file in this folder.

## Reproduce

```
python3 -I -B -m unittest
python3 -I -B commit_order_check.py --repo-root <playground checkout>
python3 -I -B run_receipt.py declared.json receipts.json
```

## Result

Commit 1: 1963fe257b7de6c0a6da700de3f6adf982b33eba

H1 and H2 are decided only on the 12 folders R never ran. The 14-folder figures are reference only.

- 12 folders R never ran (decision set), decision: H1 HELD (0/13 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 12/13; nofail_base GREEN on 11/13.
- 12 folders R never ran (decision set), decision: H2 HELD (11/11 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 11/11; nofail_base GREEN on 11/11.
- all 14 folders (reference), reference: H1 HELD (0/15 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 14/15; nofail_base GREEN on 13/15.
- all 14 folders (reference), reference: H2 HELD (13/13 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 13/13; nofail_base GREEN on 13/13.

Decision outcome: H1 HELD, H2 HELD. Skips 0, subTests 0, zero-collected runs 0 on the 12 folders; skips 0, subTests 30, zero-collected runs 0 on all 14.

## Licence boundary

The annals page states no page licence. The linked ludex-lab/ludex repository is MIT (code) and CC BY 4.0 (data), copyright Jihoon Jeong, and is not stated to cover the annals page. All fixtures here are clean-room. The corpus is this repository's own stdlib unittest suites at b9edf66f6f6ae53d4e9a2e70dc1eed2e1fb09831.

Implementation complete, not self-verified.
