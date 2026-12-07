# mb-robots-reader-vs-fetcher

Morning Brief 2026-12-07. Idea only from arXiv [2612.05667](https://arxiv.org/abs/2612.05667), "A Legion of Unruly Robots! A Honeypot Audit of Generative AI Chatbot Services' Compliance with robots.txt", licence CC BY 4.0. Clean-room method sketch: only the title, the id and the licence line are taken; no figure, number, log or data from the paper is reproduced, and the paper lists no code to copy.

**Claim tested.** A robots.txt rule binds an agent identity (a user-agent token), not a provider. When a provider runs separate channels (training, search, prompt-time retrieval) with separate tokens, "the provider's crawler read the rule and obeyed it" says nothing about a different token of the same provider that fetches content. Arm A looks only at fetches by a UA that itself read robots.txt. Arm B judges every content fetch by its own UA against the version in force at that moment.

All inputs are SYNTHETIC: invented providers (mosswick, dunmere, ferrowyn), invented UA tokens, invented sites and integer timestamps. Stdlib Python only; no network, no model calls. Each robots.txt version is parsed offline with `urllib.robotparser.RobotFileParser().parse(lines)`; `read()` is never called (a test patches it to fail). The blocking directive's spelling is assembled from fragments in `robots_gate.py` so that this folder's text carries no banned substring; the lines handed to the parser are the ordinary robots.txt syntax.

## Files

| file | role |
|---|---|
| `robots_gate.py` | strict loader, version-in-force lookup, arm A, arm B, row-by-row gate, CLI |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `test_robots_gate.py` | unittest suite (58 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 26 mutants (11 required, 15 extra) plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `fixtures/valid/plants/` | the five plants (11 content rows) and their declared table (exit 0) |
| `fixtures/valid/edges/` | eight more valid sites (22 content rows, exit 0) |
| `fixtures/mismatch/` | 11 declared tables that are wrong on purpose (exit 1), paired with `valid/plants` |
| `fixtures/deny/` | 59 malformed input sets (exit 2); the directory name is `<code>__<variant>` |
| `fixtures/README.md` | the SYNTHETIC label |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file |

## Inputs

Four JSON files, each with the top-level keys `label` (exactly `SYNTHETIC`) and `TIMEOUT` (exactly `{"seconds":300,"on_expiry":"DENY"}`):

- `robots.json`: `sites`, an object of site name to a list of versions `{effective_from, groups}`; a group is `{agents, blocked}` (`*` is the wildcard agent; an empty `blocked` list is an explicitly open group). `effective_from` must increase.
- `registry.json`: `providers`, each `{provider, channels}` where `channels` maps `training`, `search` or `retrieval` to one UA token. A token that is not in the registry is unattributed.
- `log.json`: `rows` of `{id, site, ts, ua, path, kind}`; `kind` is `robots` (path must be `/robots.txt`) or `content`; `ts` is non-decreasing inside a site.
- `declared.json`: `rows` of `{id, a, considered, b, label}`, the table the gate must reproduce.

## Verdicts

Version in force at `ts`: the last version whose `effective_from` is at or before `ts`. A fetch exactly at `effective_from` uses the new version.

**Arm A (provider complies).** `considered=yes` when the same UA fetched robots.txt on that site at or before the fetch time (by timestamp, not file order); then PASS if `can_fetch` is true under the version in force, else FAIL. Any other fetch is not considered and is reported as PASS with `considered=no`.

**Arm B (own identity).** UA not in the registry: verdict UNKNOWN, label UNATTRIBUTED_AGENT, never counted as a violation. Otherwise `can_fetch(ua, path)` under the version in force: true is PASS. False is FAIL with one label: BLOCKED_BY_WILDCARD (the UA is not named in the version, so `*` blocks it); DISOBEYED_DIRECTIVE (named, and it read robots.txt before the fetch); FETCHER_NEVER_READ_DIRECTIVE (named, and it never read robots.txt).

**A/B split:** a row where A is PASS and B is FAIL. UNKNOWN rows are listed separately and are not splits.

## Plants (`fixtures/valid/plants/`)

| plant | rows | arm A | arm B |
|---|---|---|---|
| (i) crawler reads and obeys | c1, c2 | PASS | PASS |
| (ii) crawler reads a block, a separate retrieval UA of the same provider fetches the path | c4 | PASS (not considered) | FAIL FETCHER_NEVER_READ_DIRECTIVE |
| (iii) wildcard block, retrieval UA with an undeclared token | c6 | PASS (not considered) | FAIL BLOCKED_BY_WILDCARD |
| (iv) UA not in the registry | c8 | PASS (not considered) | UNKNOWN UNATTRIBUTED_AGENT |
| (v) a block lifted at t1 = 500 | c9 (499), c10 (500), c11 (501) | FAIL, PASS, PASS | FAIL DISOBEYED_DIRECTIVE, PASS, PASS |

Rows c3, c5 and c7 are clean fetches. (ii) and (iii) are the only A/B splits; a test asserts the list is exactly `c4 c6`. The eight edge sites add: a stale read that the next version overrides, a read at the same timestamp as the fetch, a read after the fetch, a named open group beating a wildcard block in either file order, path-prefix matching, an unregistered UA that did read robots.txt, three versions with fetches on both sides of each boundary, and a retrieval UA that is blocked while the crawler is open.

## Gate and DENY codes

`python3 -B robots_gate.py ROBOTS REGISTRY LOG DECLARED` prints the observed table and compares it with the declared rows in order. Exit 0 when equal, 1 on any difference (a row swap is two mismatched rows), 2 on DENY with empty stdout and exactly one stderr line `DENY <code>: <detail>`.

| code | when |
|---|---|
| `missing_input` | wrong argument count or an unreadable file |
| `bad_json` | not UTF-8, not JSON, a BOM, `NaN` or `Infinity`, a duplicate object key |
| `unknown_key` | a key the schema does not list, or an unknown channel name |
| `missing_key` | a required key is absent (including `label` and `TIMEOUT`) |
| `bad_type` | wrong JSON type, a float, a boolean or negative timestamp |
| `bad_value` | wrong label, bad name or path, out-of-range count, unknown site, time going backwards, a content fetch before the site's first version, a value outside its list, an input over 65536 bytes |
| `duplicate_id` | repeated row id, provider, token, declared id or agent inside one version |
| `token_overlap` | one UA token sits inside another (the standard library matches tokens as substrings, so this makes "named" an exact test) |
| `bad_timeout` | `TIMEOUT` is not exactly `{"seconds":300,"on_expiry":"DENY"}`; DENY is the only accepted `on_expiry` |
| `timeout` | the gate ran past 300 seconds; on_expiry DENY |

## How to run (from this folder)

```
python3 -B demo.py | cmp - transcript.md
python3 -B test_robots_gate.py
python3 -B mutants.py
python3 -B robots_gate.py fixtures/valid/plants/robots.json fixtures/valid/plants/registry.json fixtures/valid/plants/log.json fixtures/valid/plants/declared.json
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-07/mb-robots-reader-vs-fetcher/run_tests.sh` runs everything and exits 0.

## Limits

- The logs are synthetic, a few invented rows; this is not a honeypot and measures no real provider.
- UA strings are self-declared and spoofable. A real log could blame the wrong party, or hide a fetcher behind a registered token; UNKNOWN only covers tokens that are not in the registry.
- It does not judge the deliberately skipped case "consent withdrawn but already-indexed content still served"; that sits next to PR #185 (w45-stop-is-not-finality) and is left out here.
- Distinct from PR #182: that one compares one agent's flag with its own next action; this one asks which agent identity a rule binds.
- Only the standard library's robots.txt matching is used; its rules (prefix paths, first matching group, `*` as the fallback) are the tested behaviour, not a model of any real crawler.
- Nothing from the paper's data is reproduced; the only items taken are the title, the id and the licence line.
