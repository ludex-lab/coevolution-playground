# fixtures

Every file here is SYNTHETIC: invented issue numbers (9001 and up), neutral placeholder area names and story headings ("Area A", "Sample story one"), and counts chosen to show one shape each. No page text, heading, record or table from any real issue is copied; only the shapes are modelled.

- `valid/<case>.json`: 14 issue files, one shape each (clean, cross-listed, uncounted note, counted correction, text-only table, missing story, extra story, empty issue, no table, apostrophe forms, and more).
- `declared/<name>.json`: 4 declared-rule files (`notes_counted` undeclared, false, true; and one with no cross-list phrase).
- `authored.json`: the 19 runs (issue + declared file) with the verdict and exit authored by hand before the tool ran, and the arm A result.
- `deny/<code>__<variant>/`: issue/declared pairs with one defect each (exit 2, empty stdout, one stderr line).
