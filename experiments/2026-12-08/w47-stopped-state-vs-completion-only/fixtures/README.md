# fixtures (SYNTHETIC)

Every file here is SYNTHETIC: invented agents (lark, moss, fern, wren, kite) and invented task ids. None is a real agent run, and nothing here comes from the paper's figures or data.

- `plant/`: lark submits early; moss rarely submits but leaves passing code. `expected.json` is the table declared by hand; `expected_wrong_count.json` and `expected_tie_as_flip.json` each carry one deliberate error.
- `control/`: both agents mostly submit; the declared table has no flip at any k.
- `boundary/`: submits at step 12 and 13, and short traces for k past the last step.
- `readoff/`: traces that really stopped at k=30. `planted.json` lists the planted differences and is read by the tests only.
- `violation/`: the workspace changes after a submit (must give DENY frozen_violated).
- `deny/<code>__<variant>/`: `cmd.json` holds the arguments, run with the directory as the working directory.
