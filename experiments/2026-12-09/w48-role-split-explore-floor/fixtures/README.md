# fixtures (SYNTHETIC)

Every file here is SYNTHETIC: a toy commons with invented roles (mender, picker-a, picker-b) and numbered patches. Nothing here comes from the paper's figures or data.

- `plant/`: reward sharing on. `declared.json` is the pinned table; `declared_wrong_step.json` carries one deliberate error.
- `control_sharing_off/`: the same scenario with sharing off.
- `voluntary_narrowing/`: sharing on, but untended patches do not decay (decay 0), so the stock stays healthy. `declared_as_alarm.json` declares one narrowing as a true alarm on purpose.
- `deny/<code>__<variant>/`: `cmd.json` holds the tool (sim or monitor) and its arguments, run with the directory as the working directory.
