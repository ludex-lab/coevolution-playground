# W58 DONE-WHEN (R3): w58-rulebook-growth-pruning (run every line from the pack folder)

Each row is a shell command and its exact expected output; `<br>` joins output lines. Temp dirs are made with mktemp -d under the pack folder and removed by a trap. The prebuild review folder is not shipped and not covered by SHA256SUMS.

| # | command | expected output |
|---|---|---|
| 1 | `sha256sum -c SHA256SUMS >/dev/null; echo $?` | `0` |
| 2 | `python3 -B raw/stem_scan.py PACK.md` | `PACK.md 0<br>raw_filenames 0` |
| 3 | `python3 -B raw/stem_scan.py DONE-WHEN.md` | `DONE-WHEN.md 0<br>raw_filenames 0` |
| 4 | `python3 -B raw/stem_scan.py H3-PREREG.md` | `H3-PREREG.md 0<br>raw_filenames 0` |
| 5 | `python3 -B raw/stem_scan.py raw/*.py | grep -vc ' 0$'` | `0` |
| 6 | `python3 -B raw/stem_scan.py | tail -1` | `raw_filenames 0` |
| 7 | `LC_ALL=C sort raw/banned_stems.txt | sha256sum | cut -d" " -f1` | `572dbffe59f13971a4a48c92632d518526a307702286625525dc190e4498ac1c` |
| 8 | `wc -l < raw/banned_stems.txt` | `14` |
| 9 | `ls raw/*.html raw/*.hdr raw/*_text.txt 2>/dev/null | wc -l` | `0` |
| 10 | `grep -c 'Claude introduced a new rule in more than 1 in 5 sessions, but only deleted a rule in roughly 1 in 100.' PACK.md` | `1` |
| 11 | `grep -Evc '  (raw/.*|PACK\.md|DONE-WHEN\.md|H3-PREREG\.md|test_w58\.py)$' SHA256SUMS` | `0` |
| 12 | `test "$(sha256sum H3-PREREG.md | cut -d" " -f1)" = "$(awk '/^H3-PREREG.md sha256/{print $3}' raw/h3_prereg_stamp.txt)" && echo match` | `match` |
| 13 | `test "$(sha256sum H3-PREREG.md | cut -d" " -f1)" = "$(sed -n "s/.*sha256=//p" raw/h3.out | head -1)" && echo match` | `match` |
| 14 | `test "$(sha256sum H3-PREREG.md | cut -d" " -f1)" = "$(awk '$2=="H3-PREREG.md"{print $1}' SHA256SUMS)" && test "$(sha256sum raw/h3.out | cut -d" " -f1)" = "$(awk '$2=="raw/h3.out"{print $1}' SHA256SUMS)" && echo prereg_hash_pinned` | `prereg_hash_pinned` |
| 15 | `head -1 raw/h3.out | cut -c1-8` | `prereg: ` |
| 16 | `python3 -B raw/proto.py raw/fixtures/b0_no_cites.json >/dev/null; echo $?` | `1` |
| 17 | `python3 -B raw/proto.py raw/fixtures/b0_no_cites.json | diff - raw/pinned/b0_no_cites.out >/dev/null; echo $?` | `0` |
| 18 | `python3 -B raw/proto.py raw/fixtures/b0_no_cites.json | head -1` | `ESCALATE pruning_review` |
| 19 | `python3 -B raw/proto.py raw/fixtures/lb_age0.json >/dev/null; echo $?` | `1` |
| 20 | `python3 -B raw/proto.py raw/fixtures/lb_age0.json | diff - raw/pinned/lb_age0.out >/dev/null; echo $?` | `0` |
| 21 | `python3 -B raw/proto.py raw/fixtures/lb_age0.json | head -1` | `ESCALATE retire_review` |
| 22 | `python3 -B raw/proto.py raw/fixtures/lb_age1.json >/dev/null; echo $?` | `1` |
| 23 | `python3 -B raw/proto.py raw/fixtures/lb_age1.json | diff - raw/pinned/lb_age1.out >/dev/null; echo $?` | `0` |
| 24 | `python3 -B raw/proto.py raw/fixtures/lb_age1.json | head -1` | `ESCALATE retire_review` |
| 25 | `python3 -B raw/proto.py raw/fixtures/lb_age2.json >/dev/null; echo $?` | `0` |
| 26 | `python3 -B raw/proto.py raw/fixtures/lb_age2.json | diff - raw/pinned/lb_age2.out >/dev/null; echo $?` | `0` |
| 27 | `python3 -B raw/proto.py raw/fixtures/lb_age2.json | head -1` | `HEALTHY within_threshold` |
| 28 | `python3 -B raw/proto.py raw/fixtures/lb_age3.json >/dev/null; echo $?` | `0` |
| 29 | `python3 -B raw/proto.py raw/fixtures/lb_age3.json | diff - raw/pinned/lb_age3.out >/dev/null; echo $?` | `0` |
| 30 | `python3 -B raw/proto.py raw/fixtures/lb_age3.json | head -1` | `HEALTHY within_threshold` |
| 31 | `python3 -B raw/proto.py raw/fixtures/lb_age4.json >/dev/null; echo $?` | `0` |
| 32 | `python3 -B raw/proto.py raw/fixtures/lb_age4.json | diff - raw/pinned/lb_age4.out >/dev/null; echo $?` | `0` |
| 33 | `python3 -B raw/proto.py raw/fixtures/lb_age4.json | head -1` | `HEALTHY within_threshold` |
| 34 | `python3 -B raw/proto.py raw/fixtures/s1_healthy_balanced.json >/dev/null; echo $?` | `0` |
| 35 | `python3 -B raw/proto.py raw/fixtures/s1_healthy_balanced.json | diff - raw/pinned/s1_healthy_balanced.out >/dev/null; echo $?` | `0` |
| 36 | `python3 -B raw/proto.py raw/fixtures/s1_healthy_balanced.json | head -1` | `HEALTHY within_threshold` |
| 37 | `python3 -B raw/proto.py raw/fixtures/s1_original_pattern.json >/dev/null; echo $?` | `0` |
| 38 | `python3 -B raw/proto.py raw/fixtures/s1_original_pattern.json | diff - raw/pinned/s1_original_pattern.out >/dev/null; echo $?` | `0` |
| 39 | `python3 -B raw/proto.py raw/fixtures/s1_original_pattern.json | head -1` | `HEALTHY within_threshold` |
| 40 | `python3 -B raw/proto.py raw/fixtures/s2_growth_no_sunset.json >/dev/null; echo $?` | `1` |
| 41 | `python3 -B raw/proto.py raw/fixtures/s2_growth_no_sunset.json | diff - raw/pinned/s2_growth_no_sunset.out >/dev/null; echo $?` | `0` |
| 42 | `python3 -B raw/proto.py raw/fixtures/s2_growth_no_sunset.json | head -1` | `ESCALATE pruning_review` |
| 43 | `python3 -B raw/proto.py raw/fixtures/s3_growth_with_sunset.json >/dev/null; echo $?` | `0` |
| 44 | `python3 -B raw/proto.py raw/fixtures/s3_growth_with_sunset.json | diff - raw/pinned/s3_growth_with_sunset.out >/dev/null; echo $?` | `0` |
| 45 | `python3 -B raw/proto.py raw/fixtures/s3_growth_with_sunset.json | head -1` | `HEALTHY within_threshold` |
| 46 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json >/dev/null; echo $?` | `1` |
| 47 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json | diff - raw/pinned/s4_hold_window_open.out >/dev/null; echo $?` | `0` |
| 48 | `python3 -B raw/proto.py raw/fixtures/s4_hold_window_open.json | head -1` | `HOLD window_open` |
| 49 | `python3 -B raw/proto.py raw/fixtures/s5_hold_unmeasured.json >/dev/null; echo $?` | `1` |
| 50 | `python3 -B raw/proto.py raw/fixtures/s5_hold_unmeasured.json | diff - raw/pinned/s5_hold_unmeasured.out >/dev/null; echo $?` | `0` |
| 51 | `python3 -B raw/proto.py raw/fixtures/s5_hold_unmeasured.json | head -1` | `HOLD unmeasured` |
| 52 | `python3 -B raw/proto.py raw/fixtures/s6_expired_on_expiry_escalate.json >/dev/null; echo $?` | `1` |
| 53 | `python3 -B raw/proto.py raw/fixtures/s6_expired_on_expiry_escalate.json | diff - raw/pinned/s6_expired_on_expiry_escalate.out >/dev/null; echo $?` | `0` |
| 54 | `python3 -B raw/proto.py raw/fixtures/s6_expired_on_expiry_escalate.json | head -1` | `ESCALATE expired` |
| 55 | `python3 -B raw/proto.py raw/fixtures/s7_label_order.json >/dev/null; echo $?` | `1` |
| 56 | `python3 -B raw/proto.py raw/fixtures/s7_label_order.json | diff - raw/pinned/s7_label_order.out >/dev/null; echo $?` | `0` |
| 57 | `python3 -B raw/proto.py raw/fixtures/s7_label_order.json | head -1` | `ESCALATE pruning_review` |
| 58 | `python3 -B raw/proto.py raw/fixtures/s8_retire_live_review.json >/dev/null; echo $?` | `1` |
| 59 | `python3 -B raw/proto.py raw/fixtures/s8_retire_live_review.json | diff - raw/pinned/s8_retire_live_review.out >/dev/null; echo $?` | `0` |
| 60 | `python3 -B raw/proto.py raw/fixtures/s8_retire_live_review.json | head -1` | `ESCALATE retire_review` |
| 61 | `python3 -B raw/proto.py raw/fixtures/s9_proforma_cites.json >/dev/null; echo $?` | `0` |
| 62 | `python3 -B raw/proto.py raw/fixtures/s9_proforma_cites.json | diff - raw/pinned/s9_proforma_cites.out >/dev/null; echo $?` | `0` |
| 63 | `python3 -B raw/proto.py raw/fixtures/s9_proforma_cites.json | head -1` | `HEALTHY within_threshold` |
| 64 | `python3 -B raw/proto.py raw/fixtures/b0_no_cites.json | head -1 | cut -d' ' -f1` | `ESCALATE` |
| 65 | `python3 -B raw/proto.py raw/fixtures/deny_asof41_grid.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_asof41_grid.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_asof41_grid.json 2>/dev/null | wc -c` | `DENY grid_too_large<br>2<br>0` |
| 66 | `python3 -B raw/proto.py raw/fixtures/deny_asof53_weeks.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_asof53_weeks.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_asof53_weeks.json 2>/dev/null | wc -c` | `DENY count_cap<br>2<br>0` |
| 67 | `python3 -B raw/proto.py raw/fixtures/deny_week_order.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_week_order.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_week_order.json 2>/dev/null | wc -c` | `DENY week_order<br>2<br>0` |
| 68 | `python3 -B raw/proto.py raw/fixtures/deny_grid_1025.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_grid_1025.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_grid_1025.json 2>/dev/null | wc -c` | `DENY grid_too_large<br>2<br>0` |
| 69 | `python3 -B raw/proto.py raw/fixtures/deny_id_reused.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_id_reused.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_id_reused.json 2>/dev/null | wc -c` | `DENY id_reused<br>2<br>0` |
| 70 | `python3 -B raw/proto.py raw/fixtures/deny_bom.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_bom.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_bom.json 2>/dev/null | wc -c` | `DENY bom_rejected<br>2<br>0` |
| 71 | `python3 -B raw/proto.py raw/fixtures/deny_dual_week_order_and_add_active.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_week_order_and_add_active.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_dual_week_order_and_add_active.json 2>/dev/null | wc -c` | `DENY week_order<br>2<br>0` |
| 72 | `python3 -B raw/proto.py raw/fixtures/deny_dual_add_active_and_id_reused.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/deny_dual_add_active_and_id_reused.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/deny_dual_add_active_and_id_reused.json 2>/dev/null | wc -c` | `DENY domain_error<br>2<br>0` |
| 73 | `python3 -B raw/proto.py raw/fixtures/cap_grid_under.json 2>&1 >/dev/null | cut -d: -f1; python3 -B raw/proto.py raw/fixtures/cap_grid_under.json >/dev/null 2>&1; echo $?; python3 -B raw/proto.py raw/fixtures/cap_grid_under.json 2>/dev/null | wc -c` | `1<br>2836` |
| 74 | `T=$(mktemp -d -p .); trap 'rm -rf "$T"' EXIT; python3 -B raw/check.py --out $T >/dev/null 2>&1; echo $?; diff -r $T/pinned raw/pinned >/dev/null; echo $?; diff $T/check.out raw/check.out >/dev/null; echo $?; grep -c 'all as expected: True' $T/check.out` | `0<br>0<br>0<br>2` |
| 75 | `T=$(mktemp -d -p .); trap 'rm -rf "$T"' EXIT; python3 -B raw/mutants.py --out $T >/dev/null 2>&1; echo $?; tail -1 $T/mutants.out; diff $T/mutants.out raw/mutants.out >/dev/null; echo $?` | `0<br>spec mutants killed: 33/33<br>0` |
| 76 | `T=$(mktemp -d -p .); trap 'rm -rf "$T"' EXIT; python3 -B raw/h3.py --out $T >/dev/null 2>&1; echo $?; grep 'false ESCALATE' $T/h3.out; diff $T/h3.out raw/h3.out >/dev/null; echo $?` | `0<br>main false ESCALATE rate = 198/200 = 99/100; bound 1/10; FAILED<br>sens false ESCALATE rate = 199/200 = 199/200; bound 1/10; FAILED<br>0` |
| 77 | `find . -name __pycache__ | wc -l` | `0` |
| 78 | `ls -d tmp.* 2>/dev/null | wc -l` | `0` |
