# fixtures

Every file here is SYNTHETIC: invented provider names (mosswick, dunmere, ferrowyn), invented user-agent tokens (for example mosswick-crawl, dunmere-fetch, gloamwright-scout), invented site names (p1..p5, e1..e8) and made-up integer timestamps. No real company, crawler, website or log is named or reproduced, and nothing comes from the paper's data. Each input file also carries the required top-level key `"label": "SYNTHETIC"`; the loader rejects any other value.

- `valid/plants/`: the five plants p1-p5 and their declared table (exit 0).
- `valid/edges/`: eight more valid sites e1-e8 (exit 0).
- `mismatch/<name>/declared.json`: declared tables that are wrong on purpose, run against `valid/plants/` (exit 1).
- `deny/<code>__<variant>/`: four-file input sets with one defect each (exit 2, empty stdout, one stderr line).
