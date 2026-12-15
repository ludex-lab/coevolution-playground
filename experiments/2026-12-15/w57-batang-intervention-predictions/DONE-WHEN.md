# W57 DONE-WHEN: w57-batang-intervention-predictions (run every line from the pack folder)

Each row is a shell command and its exact expected output (multi-line expectations are joined by newlines). The stem checks call raw/stem_scan.py, which reads raw/banned_stems.txt and also applies the folded token check; the canon check compares the sorted stem list against a fixed sha256, so this file never spells the stems.

| # | command | expected output |
|---|---|---|
| 1 | `sha256sum -c SHA256SUMS >/dev/null; echo $?` | `0` |
| 2 | `python3 -B raw/stem_scan.py PACK.md` | `PACK.md 0<br>raw_filenames 0` |
| 3 | `python3 -B raw/stem_scan.py DONE-WHEN.md` | `DONE-WHEN.md 0<br>raw_filenames 0` |
| 4 | `python3 -B raw/stem_scan.py raw/*.py raw/*.out raw/*.json | grep -vc " 0$"` | `0` |
| 5 | `python3 -B raw/stem_scan.py | tail -1` | `raw_filenames 0` |
| 6 | `LC_ALL=C sort raw/banned_stems.txt | sha256sum | cut -d" " -f1` | `572dbffe59f13971a4a48c92632d518526a307702286625525dc190e4498ac1c` |
| 7 | `wc -l < raw/banned_stems.txt` | `14` |
| 8 | `python3 -B raw/proto.py raw/fixtures/s1_healthy.json >/dev/null; echo $?` | `0` |
| 9 | `python3 -B raw/proto.py raw/fixtures/s1_healthy.json | diff - raw/pinned/s1_healthy.out >/dev/null; echo $?` | `0` |
| 10 | `python3 -B raw/proto.py raw/fixtures/s1_healthy.json | head -1 | cut -d' ' -f1` | `HEALTHY` |
| 11 | `python3 -B raw/proto.py raw/fixtures/s2_escalate_method_review.json >/dev/null; echo $?` | `1` |
| 12 | `python3 -B raw/proto.py raw/fixtures/s2_escalate_method_review.json | diff - raw/pinned/s2_escalate_method_review.out >/dev/null; echo $?` | `0` |
| 13 | `python3 -B raw/proto.py raw/fixtures/s2_escalate_method_review.json | head -1 | cut -d' ' -f1` | `ESCALATE` |
| 14 | `python3 -B raw/proto.py raw/fixtures/s3_hold_unmeasured.json >/dev/null; echo $?` | `1` |
| 15 | `python3 -B raw/proto.py raw/fixtures/s3_hold_unmeasured.json | diff - raw/pinned/s3_hold_unmeasured.out >/dev/null; echo $?` | `0` |
| 16 | `python3 -B raw/proto.py raw/fixtures/s3_hold_unmeasured.json | head -1 | cut -d' ' -f1` | `HOLD` |
| 17 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json >/dev/null; echo $?` | `1` |
| 18 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json | diff - raw/pinned/s4_hold_window_open.out >/dev/null; echo $?` | `0` |
| 19 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json | head -1 | cut -d' ' -f1` | `HOLD` |
| 20 | `python3 -B raw/proto.py raw/fixtures/s5_expired_on_expiry_escalate.json >/dev/null; echo $?` | `1` |
| 21 | `python3 -B raw/proto.py raw/fixtures/s5_expired_on_expiry_escalate.json | diff - raw/pinned/s5_expired_on_expiry_escalate.out >/dev/null; echo $?` | `0` |
| 22 | `python3 -B raw/proto.py raw/fixtures/s5_expired_on_expiry_escalate.json | head -1 | cut -d' ' -f1` | `ESCALATE` |
| 23 | `python3 -B raw/proto.py raw/fixtures/s6_goodhart_tiny.json >/dev/null; echo $?` | `0` |
| 24 | `python3 -B raw/proto.py raw/fixtures/s6_goodhart_tiny.json | diff - raw/pinned/s6_goodhart_tiny.out >/dev/null; echo $?` | `0` |
| 25 | `python3 -B raw/proto.py raw/fixtures/s6_goodhart_tiny.json | head -1 | cut -d' ' -f1` | `HEALTHY` |
| 26 | `python3 -B raw/proto.py raw/fixtures/s7_boundary_gap_equals_tol.json >/dev/null; echo $?` | `0` |
| 27 | `python3 -B raw/proto.py raw/fixtures/s7_boundary_gap_equals_tol.json | diff - raw/pinned/s7_boundary_gap_equals_tol.out >/dev/null; echo $?` | `0` |
| 28 | `python3 -B raw/proto.py raw/fixtures/s7_boundary_gap_equals_tol.json | head -1 | cut -d' ' -f1` | `HEALTHY` |
| 29 | `python3 -B raw/proto.py raw/fixtures/deny_edit_size.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_edit_size.json >/dev/null 2>&1; echo $?` | `DENY chain_broken<br>2` |
| 30 | `python3 -B raw/proto.py raw/fixtures/deny_pred_tick_after_intv.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_pred_tick_after_intv.json >/dev/null 2>&1; echo $?` | `DENY prediction_after_intervention<br>2` |
| 31 | `python3 -B raw/proto.py raw/fixtures/deny_unknown_caretaker.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_unknown_caretaker.json >/dev/null 2>&1; echo $?` | `DENY unknown_caretaker<br>2` |
| 32 | `python3 -B raw/proto.py raw/fixtures/deny_bad_kind.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_bad_kind.json >/dev/null 2>&1; echo $?` | `DENY bad_kind<br>2` |
| 33 | `python3 -B raw/proto.py raw/fixtures/cap_grid_over.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/cap_grid_over.json >/dev/null 2>&1; echo $?` | `DENY grid_too_large<br>2` |
| 34 | `python3 -B raw/proto.py raw/fixtures/cap_rat_den_over.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/cap_rat_den_over.json >/dev/null 2>&1; echo $?` | `DENY bad_rational<br>2` |
| 35 | `python3 -B raw/proto.py raw/fixtures/deny_dual_unk_and_miss.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_unk_and_miss.json >/dev/null 2>&1; echo $?` | `DENY unknown_key<br>2` |
| 36 | `python3 -B raw/proto.py raw/fixtures/deny_dual_miss_and_type.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_miss_and_type.json >/dev/null 2>&1; echo $?` | `DENY missing_field<br>2` |
| 37 | `python3 -B raw/proto.py raw/fixtures/deny_dual_bad_kind_and_bad_id.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_bad_kind_and_bad_id.json >/dev/null 2>&1; echo $?` | `DENY bad_kind<br>2` |
| 38 | `python3 -B raw/proto.py raw/fixtures/deny_dual_dupid_and_bad_direction.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_dupid_and_bad_direction.json >/dev/null 2>&1; echo $?` | `DENY duplicate_id<br>2` |
| 39 | `python3 -B raw/proto.py raw/fixtures/deny_dual_unknown_caretaker_and_bad_direction.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_unknown_caretaker_and_bad_direction.json >/dev/null 2>&1; echo $?` | `DENY unknown_caretaker<br>2` |
| 40 | `python3 -B raw/proto.py raw/fixtures/deny_dual_domain_and_chain.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_domain_and_chain.json >/dev/null 2>&1; echo $?` | `DENY domain_error<br>2` |
| 41 | `python3 -B raw/proto.py raw/fixtures/deny_dual_edit_tick_after_intervention.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_edit_tick_after_intervention.json >/dev/null 2>&1; echo $?` | `DENY chain_broken<br>2` |
| 42 | `python3 -B raw/proto.py raw/fixtures/deny_dual_after_and_window_before.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_after_and_window_before.json >/dev/null 2>&1; echo $?` | `DENY window_before_intervention<br>2` |
| 43 | `python3 -B raw/proto.py raw/fixtures/deny_edit_size.json 2>/dev/null | wc -c` | `0` |
| 44 | `python3 -B raw/proto.py raw/fixtures/deny_edit_size.json 2>&1 >/dev/null | wc -l` | `1` |
| 45 | `python3 -B raw/proto.py raw/fixtures/anchor_match_input.json --expect-count 8 --expect-tip 8aa7e0a6d9d778cedd98c1b6445276a681babcf893e3e0e9ad8148592a3f12da >/dev/null; echo $?` | `0` |
| 46 | `python3 -B raw/proto.py raw/fixtures/anchor_match_input.json --expect-count 9 2>&1 >/dev/null | cut -d: -f1` | `DENY truncated` |
| 47 | `python3 -B raw/proto.py raw/fixtures/anchor_match_input.json --expect-tip ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff 2>&1 >/dev/null | cut -d: -f1` | `DENY truncated` |
| 48 | `python3 -B raw/proto.py raw/fixtures/trunc_tail_pair_removed.json | head -1` | `HEALTHY all_decided` |
| 49 | `python3 -B raw/proto.py raw/fixtures/trunc_tail_pair_removed.json --expect-count 8 2>&1 >/dev/null | cut -d: -f1` | `DENY truncated` |
| 50 | `python3 -B raw/proto.py raw/fixtures/trunc_tail_pair_removed.json --expect-tip 8aa7e0a6d9d778cedd98c1b6445276a681babcf893e3e0e9ad8148592a3f12da 2>&1 >/dev/null | cut -d: -f1` | `DENY truncated` |
| 51 | `python3 -B raw/proto.py raw/fixtures/trunc_tail_one_removed.json 2>&1 >/dev/null | cut -d: -f1` | `DENY unknown_ref` |
| 52 | `python3 -B raw/proto.py raw/fixtures/rewrite_recomputed_chain.json | head -1` | `HEALTHY all_decided` |
| 53 | `python3 -B raw/proto.py raw/fixtures/rewrite_recomputed_chain.json --expect-tip 8aa7e0a6d9d778cedd98c1b6445276a681babcf893e3e0e9ad8148592a3f12da 2>&1 >/dev/null | cut -d: -f1` | `DENY truncated` |
| 54 | `python3 -B raw/proto.py raw/fixtures/cap_grid_under.json >/dev/null 2>&1; echo $?` | `1` |
| 55 | `python3 -B raw/proto.py raw/fixtures/cap_grid_at.json >/dev/null 2>&1; echo $?` | `1` |
| 56 | `python3 -B raw/proto.py raw/fixtures/h4_rate_order_differs.json | diff - raw/pinned/h4_rate_order_differs.out >/dev/null; echo $?` | `0` |
| 57 | `python3 -B raw/proto.py raw/fixtures/h4_rate_order_differs.json | awk '/^caretaker /{printf "%s ", $2}' | sed 's/ $//'` | `C1 C2 C3` |
| 58 | `python3 -B raw/proto.py raw/fixtures/h4_rate_order_differs.json | awk '/^caretaker /{for(i=1;i<=NF;i++) if ($i ~ /^failed_rate=/) printf "%s ", substr($i,13)}' | sed 's/ $//'` | `0 1 1` |
| 59 | `python3 -B raw/proto.py raw/fixtures/h4_rate_order_differs.json | grep -ciE 'rank|order_by|score|overall|combined'` | `0` |
| 60 | `T=$(mktemp -d ./run.XXXXXX); python3 -B raw/check.py --out $T >/dev/null; diff -r $T/fixtures raw/fixtures >/dev/null && diff -r $T/pinned raw/pinned >/dev/null && diff $T/check.out raw/check.out >/dev/null; echo $?; rm -rf $T` | `0` |
| 61 | `grep -c "ok=False" raw/check.out` | `0` |
| 62 | `grep -o "DENY codes exercised ([0-9]*)" raw/check.out` | `DENY codes exercised (29)` |
| 63 | `grep -o "measured worst case = [0-9]* bits; BIT_BUDGET = [0-9]*" raw/check.out` | `measured worst case = 22 bits; BIT_BUDGET = 32` |
| 64 | `T=$(mktemp -d ./run.XXXXXX); python3 -B raw/mutants.py --out $T >/dev/null; diff $T/mutants.out raw/mutants.out >/dev/null; echo $?; rm -rf $T` | `0` |
| 65 | `grep -o "spec mutant runs killed: [0-9]*/[0-9]*" raw/mutants.out` | `spec mutant runs killed: 18/18` |
| 66 | `grep -c "SURVIVED" raw/mutants.out` | `0` |
| 67 | `grep -o "cap mutant runs killed: [0-9]*/[0-9]*" raw/mutants.out` | `cap mutant runs killed: 16/16` |
| 68 | `find . -name __pycache__ | wc -l` | `0` |
| 69 | `grep -c "EQUIVALENT (excluded)" raw/mutants.out` | `1` |
| 70 | `grep -c "S12 .*KILLED" raw/mutants.out` | `1` |
| 71 | `grep -c "@toctou_A: orig exit 0" raw/mutants.out` | `1` |
| 72 | `python3 -B raw/proto.py raw/stage6/stage6_nested_dup_before_nan.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/stage6/stage6_nested_dup_before_nan.json >/dev/null 2>&1; echo $?` | `DENY duplicate_key<br>2` |
| 73 | `python3 -B raw/proto.py raw/stage6/stage6_negative_before_nan.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/stage6/stage6_negative_before_nan.json >/dev/null 2>&1; echo $?` | `DENY bad_number<br>2` |
| 74 | `python3 -B raw/proto.py raw/stage6/stage6_syntax_before_dup.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/stage6/stage6_syntax_before_dup.json >/dev/null 2>&1; echo $?` | `DENY bad_json<br>2` |
| 75 | `python3 -B raw/proto.py raw/stage6/stage6_nested_dup_before_negative.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/stage6/stage6_nested_dup_before_negative.json >/dev/null 2>&1; echo $?` | `DENY duplicate_key<br>2` |
| 76 | `python3 -B raw/stem_scan.py raw/stage6/*.json test_w57.py | grep -vc " 0$"` | `0` |
| 77 | `python3 -B -m unittest 2>&1 | tail -1` | `OK` |
| 78 | `find . -name __pycache__ -o -name '*.pyc' -o -name 'run.*' | wc -l` | `0` |
