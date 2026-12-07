# w46-daily-count-reconcile: demo (SYNTHETIC issues, no network)

## 1. Arm A (naive table sum = blocks) and arm B (declared rules) on 19 authored runs
run  issue file                   declared        A      B                                 exit
r01  v01_clean                    d_undeclared    OK     RECONCILED                        0
r02  v02_crosslisted              d_undeclared    ALARM  RECONCILED                        0
r03  v03_crosslisted_two          d_undeclared    ALARM  RECONCILED                        0
r04  v04_uncounted_note           d_false         ALARM  RECONCILED                        0
r05  v04_uncounted_note           d_undeclared    ALARM  RECONCILED                        0
r06  v05_counted_correction       d_undeclared    OK     HOLD note_convention_undeclared   1
r07  v05_counted_correction       d_true          OK     RECONCILED                        0
r08  v05_counted_correction       d_false         OK     ESCALATE unexplained_difference   1
r09  v06_text_only                d_undeclared    ALARM  SAFE_FALLBACK not_measured        0
r10  v07_missing_story            d_undeclared    ALARM  ESCALATE unexplained_difference   1
r11  v08_extra_story              d_undeclared    ALARM  ESCALATE unexplained_difference   1
r12  v09_empty_zeros              d_undeclared    OK     RECONCILED                        0
r13  v10_no_table                 d_undeclared    ALARM  SAFE_FALLBACK not_measured        0
r14  v11_entity_apostrophe        d_false         ALARM  RECONCILED                        0
r15  v12_typographic_apostrophe   d_undeclared    ALARM  ESCALATE unexplained_difference   1
r16  v13_note_plus                d_undeclared    ALARM  HOLD note_convention_undeclared   1
r17  v14_zero_table_one_story     d_undeclared    ALARM  ESCALATE unexplained_difference   1
r18  v02_crosslisted              d_no_crosslist  ALARM  ESCALATE unexplained_difference   1
r19  v13_note_plus                d_true          ALARM  ESCALATE unexplained_difference   1
authored equals observed: 19 of 19

## 2. One full output line per verdict
issue=9002 table=4 cross_listed=1 stories=3 notes=0 difference=0 story verdict=RECONCILED
  exit=0
issue=9005 table=5 cross_listed=0 stories=4 notes=1 difference=-1 story verdict=HOLD note_convention_undeclared
  exit=1
issue=9007 table=4 cross_listed=0 stories=3 notes=0 difference=-1 story verdict=ESCALATE unexplained_difference
  exit=1
issue=9006 table=n/a cross_listed=n/a stories=3 notes=0 difference=n/a story verdict=SAFE_FALLBACK not_measured on_unmeasured=HOLD
  exit=0

## 3. The same note, three conventions (issue 9005)
d_undeclared  -> HOLD note_convention_undeclared (exit 1)
d_true        -> RECONCILED (exit 0)
d_false       -> ESCALATE unexplained_difference (exit 1)

## 4. Apostrophe forms (ASCII and entity match; the typographic one alone does not)
v04_uncounted_note           -> RECONCILED (exit 0)
v11_entity_apostrophe        -> RECONCILED (exit 0)
v12_typographic_apostrophe   -> ESCALATE unexplained_difference (exit 1)

## 5. Bad input: exit 2, empty stdout, one stderr line
exit=2 stdout_bytes=0 DENY bad_count: row 0 count must be an integer or null
exit=2 stdout_bytes=0 DENY unknown_key: row 0 has unknown key note
exit=2 stdout_bytes=0 DENY bad_timeout: TIMEOUT must be exactly {"seconds":60,"on_expiry":"DENY"}
exit=2 stdout_bytes=0 DENY missing_input: cannot read declared.json
