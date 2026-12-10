# fixtures (SYNTHETIC)

Every file here is SYNTHETIC: invented workers (amber, birch, cedar), invented keys, units and numbers. Nothing comes from the paper.

- `expected_wrong.json`: the declared verdict table with one deliberately wrong row (`p-bridge-decoy` declared `OK`); `check.py --expect` exits 1 on it.
- `deny/<code>__<variant>/`: 34 malformed-input cases over 12 codes. Each has `cmd.json` (the arguments, relative to the case folder) and only the files that differ from the pinned set. Each must exit 2 with empty stdout and one stderr line `DENY <code>: <detail>`.
