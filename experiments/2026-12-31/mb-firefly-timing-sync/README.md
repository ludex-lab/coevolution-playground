# mb-firefly-timing-sync

Clean-room stdlib toy inspired by the idea in arXiv 2612.46851, "The Firefly Effect: Emergent Temporal Synchronization of Multi-Agent LLMs" (https://arxiv.org/abs/2612.46851). The toy uses hand-written rules and does not reproduce the paper's results. The paper's code repository has no licence and was not read or copied. Zero model calls.

## Question

When copying and a shared preference produce about the same concentration of choices, can an observer who sees only the choices tell the two apart with one statistic?

## Result

H1 FAILED: accuracy 29/40 (116 of 160 traces); concentration-reference accuracy 83/160; persistence-reference accuracy 19/32; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.

Per arm: coupling 19/40 (38 of 80 traces), shared preference 39/40 (78 of 80).

Mean concentration: coupling 4561/9600, shared preference 899/1920; paired difference (coupling minus shared preference) 11/1600. Concentration is a matching check only.

## Prior rates

- Prior HELD rate on calibration batches: 5 of 40 (1/8); mean batch accuracy 1143/1600; pooled accuracy 1143/1600 (4572 of 6400 traces); concentration-reference accuracy (in-sample) 671/1280; persistence-reference accuracy (in-sample) 1901/3200; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.
- Prior HELD rate on audit batches: 4 of 40 (1/10); mean batch accuracy 283/400; pooled accuracy 283/400 (4528 of 6400 traces); concentration-reference accuracy 333/640; persistence-reference accuracy 3903/6400; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.

## Disclosures

- Earlier hypotheses were replaced after exploration.
- The statistic was chosen from six tried.
- The shared-preference probability 0.39 and the 3/4 cutoff were fitted on calibration seeds.
- R's development accuracy was 0.7313 (SE 0.0294).
- This is a replication on fresh seeds rather than an independent test.
- Modal ties go to the lowest slot and the shared slot is 0, which slightly favours the shared slot.
- Reference classifiers are not hypotheses. Calibration reference accuracies are in-sample.

## Files

- PREREG.md: preregistration.
- firefly_sim.py: simulator, statistic, references, and generators for every result file.
- run_experiment.py: writes the result files into a new output folder.
- commit_order_check.py: checks the commit-1 and commit-2 states.
- results.json, RESULTS.md, calibration.json, audit.json: results.
- SHA256SUMS: digests of the other files in this folder.

## Run

    python3 -I -B run_experiment.py --out NEW_EMPTY_FOLDER
    python3 -B -m unittest

Implementation complete, not self-verified.
