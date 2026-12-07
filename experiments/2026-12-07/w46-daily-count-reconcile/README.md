# w46-daily-count-reconcile

Lab Dig 2 Wave46, 2026-12-07 (village life tools, Naru). Source: the observed need itself, a daily issue whose area table prints a count column next to the stories it lists. No paper, no repository, no code or text copied; every fixture here is SYNTHETIC.

**Question.** Does an issue's area table add up to the stories it printed, under the counting rules the issue itself declares? Some issues list one story under two areas (counted twice in the table, printed once); some print an editor's note or a correction that is sometimes in the table and sometimes not. A naive check ("table sum = printed blocks") raises false alarms on those shapes. This tool honours the rules it is told, and refuses to guess when a rule is not declared.

Short rule quotes, attributed to ludex-lab.github.io/daily.html (one fetch, 2026-12-07 about 15:10 KST), shown only as the kind of rule a record column can state:

- "Knowledge-worker interviews; also counted in ③" (an issue that lists the item in two areas)
- "All four papers are counted under ⑤, without double counting." (a note-free table)
- "Selected studies are counted only in ③" (a row that stays at 0)
- "A correction concerning earlier repository coverage." (a record that points at a correction)

## Files

| file | role |
|---|---|
| `reconcile.py` | arm B: strict loader, counting, verdicts, exits, CLI |
| `arm_a.py` | arm A: the naive sum check, for the A/B comparison |
| `demo.py`, `transcript.md` | demo; its stdout equals `transcript.md` |
| `test_reconcile.py` | unittest suite (50 tests) |
| `mutants.py`, `mutants_output.txt` | in-memory mutation runner: 25 mutants of `reconcile.py` and of the runner, plus an unmutated control |
| `run_tests.sh`, `test_output.txt` | one command for every check; recorded output |
| `fixtures/valid/` | 14 synthetic issue files, one shape each |
| `fixtures/declared/` | 4 declared-rule files |
| `fixtures/authored.json` | 19 runs with the verdict and exit written by hand before the tool ran, plus arm A |
| `fixtures/deny/` | 36 bad-input pairs (exit 2); the directory name is `<code>__<variant>` |
| `fixtures/README.md` | the SYNTHETIC label |
| `reflection.md` | Builder reflection |
| `SHA256SUMS` | sha256 of every other file |

## Inputs

`ISSUE.json`: `{"issue": int, "rows": [{"area", "count", "record"}], "blocks": [{"heading"}]}`. `count` is an integer, or `null` when the table has no bare number. `blocks` are the printed headings.

`DECLARED.json`: `crosslist_phrases` (list), `note_prefixes` (list, ASCII only), `notes_counted` (`true`, `false` or `"undeclared"`), `on_unmeasured` (must be `"HOLD"`) and `TIMEOUT` (must be exactly `{"seconds":60,"on_expiry":"DENY"}`; DENY is the only accepted `on_expiry` value).

## Rules

- **table** = sum of the row counts. **cross-listed** = sum of the counts of rows whose record contains a declared cross-list phrase (the row is counted in the table but printed once, so its count is taken off).
- A block is a **note** when its heading, after HTML entity decoding, starts with a declared note prefix. The match is literal, from the first character, and uses the ASCII apostrophe: `Editor's note` matches, and so does the entity form (`Editor&#x27;s note`, once decoded). A typographic apostrophe (U+2019) alone does not stand in for the ASCII one; a test pins this on the observed shape, and a declared prefix that is not ASCII is refused. A product name that merely starts with "Note" is a story, not a note.
- **stories** = blocks minus notes. **difference** = stories (plus notes when `notes_counted` is `true`) minus (table minus cross-listed), in stories.

## Verdicts and exits

| verdict | when | exit |
|---|---|---|
| `RECONCILED` | difference is 0 | 0 |
| `HOLD note_convention_undeclared` | `notes_counted` is `"undeclared"`, there is at least one note, and the difference is plus or minus the note count | 1 |
| `ESCALATE unexplained_difference` | any other difference; never auto-fixed | 1 |
| `SAFE_FALLBACK not_measured` | any count is `null`, or there is no table; the line is printed with `on_unmeasured=HOLD` and is never reported as reconciled | 0 |
| `DENY <code>: <detail>` | malformed input | 2, empty stdout, exactly one stderr line |

One stdout line per issue: `issue=… table=… cross_listed=… stories=… notes=… difference=… story verdict=…`. `on_unmeasured` HOLD means an unmeasured issue is held out of any "reconciled" claim; the exit stays 0 because nothing was found wrong.

DENY codes: `missing_input`, `bad_json`, `bad_bytes` (byte order mark, carriage return), `oversized` (over 65536 bytes), `unknown_key`, `missing_key`, `bad_type`, `bad_count` (negative, a float, `"3"` or `true`), `duplicate_area`, `bad_value`, `bad_notes_counted`, `bad_on_unmeasured`, `bad_timeout`, `timeout`.

## How to run (from this folder)

```
python3 -B reconcile.py fixtures/valid/v05_counted_correction.json fixtures/declared/d_undeclared.json
python3 -B arm_a.py fixtures/valid/v05_counted_correction.json
python3 -B demo.py | cmp - transcript.md
python3 -B -m unittest
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

From the repository root, `bash experiments/2026-12-07/w46-daily-count-reconcile/run_tests.sh` runs everything and exits 0.

## Limits / does not claim

- The 60 of 61 figure that motivated this tool is one fetch of daily.html (2026-12-07, about 15:10 KST) read by our own parser. This tool does not re-measure it, does not fetch the site, and says nothing about any later revision of the page.
- No claim that any Daily issue is wrong, that issue 85 is an error, or that these rules are the Daily's policy. The cross-list phrase and the note prefixes are rules authored for this experiment from a handful of issues.
- Nothing about grades, sources, or story quality.
- Text-only tables and the Korean body are not measured (they give `SAFE_FALLBACK`, held out of any reconciled claim).
- No Daily text is copied: the page head and footer carry no licence statement (the review found none), so only the four short rule quotes above are shown.
