# w67-annals-daily-reissue-link

Clean-room stdlib check. It links an authored table of Annals statements that a Daily issue was issued again to the revision-note labels printed on that issue. It does not judge whether a correction was right, and it does not claim that any Daily issue is wrong.

## Demo

```
python3 -I -B link_reissue.py observed_events.json observed_notes.json
python3 -I -B -m unittest discover -s . -p 'test_*.py' -v
```

`demo.out` is the stdout of the observed run.

## Observed summary

`summary issues=27 linked=23 unlinked=1 hold=1 hold_label=2 one_language=0 not_reissued=0 naive_no_correction_label=9`

- Issue 72: UNLINKED
- Issue 76: HOLD_REASON
- Issues 61 and 62: HOLD_LABEL

A planted correction reissue with no note is UNLINKED. A clarification or supplement note in both languages links a correction reason. A note in only one language is ONE_LANGUAGE. An editor's note alone does not count as a revision note.

Malformed input is DENY, exit 2, empty stdout. That includes JSON `true` where an integer is required, duplicate issue rows in the notes table, and a note row missing `en` or `ko`. A missing note row for an issue that appears in the events table still means empty labels.

## Status of the 27-issue classification

The 27-issue classification is UNVERIFIED as village policy. It is a hand classification of the 2026-12-28 15:04 KST fetch, not an editorial rule.

## Licence

The Daily and Annals page licence is unstated. No village prose is included. The fixtures are authored integer and enum label tables only.
