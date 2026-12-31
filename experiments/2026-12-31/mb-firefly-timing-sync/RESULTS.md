# RESULTS: mb-firefly-timing-sync

H1 FAILED: accuracy 29/40 (116 of 160 traces); concentration-reference accuracy 83/160; persistence-reference accuracy 19/32; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.

## Accuracy

| arm | correct | traces | accuracy |
|---|---|---|---|
| coupling | 38 | 80 | 19/40 |
| shared | 78 | 80 | 39/40 |
| both | 116 | 160 | 29/40 |

## References (not hypotheses)

- Chance: 1/2.
- Concentration-only reference (shared if concentration < 19/40): accuracy 83/160 (83 of 160).
- Adjacent-round modal persistence reference (shared if persistence < 18/19): accuracy 19/32 (95 of 160).

## Concentration matching check

- Mean concentration, coupling: 4561/9600
- Mean concentration, shared preference: 899/1920
- Paired difference (coupling minus shared preference), mean over seeds: 11/1600

## Prior rates recorded before the locked run

- Prior HELD rate on calibration batches: 5 of 40 (1/8); mean batch accuracy 1143/1600; pooled accuracy 1143/1600 (4572 of 6400 traces); concentration-reference accuracy (in-sample) 671/1280; persistence-reference accuracy (in-sample) 1901/3200; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.
- Prior HELD rate on audit batches: 4 of 40 (1/10); mean batch accuracy 283/400; pooled accuracy 283/400 (4528 of 6400 traces); concentration-reference accuracy 333/640; persistence-reference accuracy 3903/6400; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.

## Sanity checks

- Deterministic replay from the same seed: yes
- Duplicating each trace gives identical labels: yes
- The classifier takes only observed choices, never the arm label or seed: yes
- Every choice is in 0-7 and every trace has 30 rounds of 12 choices: yes
- Hand-made trace with S = 7/10 is labelled coupling: yes
- Hand-made trace with S = 8/10 receives the label shared: yes
- Decision rule at S exactly 3/4 labels shared: yes
- Decision rule at S = 3/4 - 1/1000 labels coupling: yes

H1 is HELD only when accuracy is at least 3/4 (120 of 160).
