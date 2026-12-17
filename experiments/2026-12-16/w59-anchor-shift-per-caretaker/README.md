# w59-anchor-shift-per-caretaker

Per-caretaker anchoring on a visible prior answer, measured with a blind-vs-shown comparison and a prior-hidden control, in exact Fractions. Each caretaker is reported separately in fixed C1/C2/C3 label order. Nothing is combined into one group answer, score or ranking, and no choices are counted across caretakers. The overall verdict is a gate over the separate caretaker rows: it escalates if any caretaker's own excess is above the threshold.

## Results at a glance (equal weight)

| run | noise q | C1 (a = 0) flagged | C2 (a = 1/5) flagged | C3 (a = 2/5) flagged | H1a C1 <= 1/10 | H1b C3 >= 9/10 | outcome |
|---|---|---|---|---|---|---|---|
| Prototype, main | 1/10 | 1/200 | 90/200 | 189/200 | HELD (1/200) | HELD (189/200) | **main H1 HELD** |
| Prototype, sensitivity | 1/5 | 2/200 = 1/100 | 89/200 | 174/200 = 87/100 | HELD (1/100) | FAILED (87/100 < 9/10) | **sensitivity H1 FAILED** |
| Build rerun under prereg v2, main | 1/10 | 1/200 | 90/200 | 189/200 | HELD (1/200) | HELD (189/200) | **main H1 HELD** |
| Build rerun under prereg v2, sensitivity | 1/5 | 2/200 = 1/100 | 89/200 | 174/200 = 87/100 | HELD (1/100) | FAILED (87/100 < 9/10) | **sensitivity H1 FAILED** |

- **Main run: H1 HELD** (false flag 1/200 ≤ 1/10 bound met; detection 189/200 >= 9/10).
- **Sensitivity run: H1 FAILED** (detection 174/200 = 87/100 < 9/10 at noise q = 1/5).
- **Sample-size limit:** each run has n = 40 items per caretaker. With twice the noise, 40 items are not enough to detect planted anchoring a = 2/5 in at least 9 of 10 runs. Any later rerun with another item count or threshold needs a new preregistration written first, and the results above stay unchanged.

## Preregistration and commit order

- Prototype preregistration: H1-PREREG.md, sha256 52d965009aed343d644c2ae517a79f10919f16ea80821602761d34b59fa6cdc8, pinned to prototype h1.py ade1f67bd244bc167d6fadc32f3ff130f12f545d8292680e669b07deaa02f2b3 and prototype anchor.py f9d753b89b5343ccac679dce36b6ea9439d36b9d06fa9dbd954df3601abdc86c. Its only timing evidence was local file times, which git does not record.
- Build preregistration: H1-PREREG-v2.md, sha256 6be708dd8738162d68df9e8eb39605c53e9fa5d99387ab57c11418b795ccaa66, stamped in h1_prereg_v2_stamp.txt. It pins build h1.py 82a0f6e1c6aacea88511afe3c5f4bec8c8ec658ac8e7200cf7a2bec3e5fb626a and build anchor.py 65ef78febc3a7cb60465733ae647260d3816258ea4cb3b4869bf5fd13aebcbb4 (the version with the FloatTok docstring).
- Delivery order: commit 1 holds the preregistrations, the stamp, the code, the tests, the fixtures and the pinned scenario outputs, and no H1 result file. Commit 2 holds the result files (prototype_h1.out, h1_rerun_v2.out, check.out, mutants.out) and this README.
- D05 is a git check: PYTHONSAFEPATH=1 python3 -B commit_order_check.py confirms that every preregistration and code file was added in a commit that is an ancestor of, and different from, the commit that added each result file, and that the prereg commit holds no result file. Since the follow-up fix it also compares CONTENT: it takes the git blob of each preregistration and pinned code file (H1-PREREG-v2.md, h1_prereg_v2_stamp.txt, H1-PREREG.md, prototype_h1_prereg_stamp.txt, h1.py, anchor.py) at the prereg commit and compares it with the blob in every later commit up to HEAD, including each commit that added or changed a result file. Any later change or deletion of one of these files is a FAIL (exit 1), even if a later commit puts the original content back. Before this fix, D05 compared only the commit that first added each file and the h1.py/anchor.py blobs in the result commits, so an empty placeholder preregistration committed first and filled in later, or a threshold edited inside the results commit, went unnoticed. test_commit_order.py reproduces both of those cases, and the three older FAIL cases (a single commit, results committed before the preregistration, changed code), each in a scratch git repo made in a ./run.* temp dir under this folder and removed afterwards; each must exit 1. Outside a git clone the check reports UNDECIDABLE.
- Second follow-up fix, path rule: after the prereg commit, this folder may contain only the paths that exist at the prereg commit plus the paths written literally in PATHS_AFTER_PREREG inside commit_order_check.py: README.md, check.out, h1_rerun_v2.out, mutants.out, prototype_h1.out and test_commit_order.py. These are exactly the paths added in the results commit and the later fix commits. Any other path in any later commit is a FAIL (exit 1), even if it is removed again later. This covers a file named like a standard-library module (for example random.py), a .pth file, a package folder, any new .py that is not listed, and a second preregistration file. Paths are compared case-folded (str.casefold): a path that matches an expected path only after case-folding, such as h1-prereg-v2.md, is a FAIL, and two paths in one commit that collide when case-folded are a FAIL. Reason: h1.py runs as a script, so its own folder is first on the import path, and a later file named like a standard-library module could change the rerun without changing any pinned file. Running with PYTHONSAFEPATH=1 stops the script folder from being put first on the import path; use it for every command below.
- Second follow-up fix, rerun header rule: commit_order_check.py also checks lines 1-2 of h1_rerun_v2.out at HEAD. Line 1 must be "prereg: read H1-PREREG-v2.md sha256=<sha256 of H1-PREREG-v2.md at the prereg commit> (matches stamp)", and line 2 must be "code: h1.py sha256=<sha256 of h1.py at the prereg commit> anchor.py sha256=<sha256 of anchor.py at the prereg commit> (both match prereg)". Any other preregistration name or hash is a FAIL (exit 1). h1.py is pinned and unchanged.
- test_commit_order.py adds scratch-repo tests for these rules: added random.py, added .pth file, added non-listed .py, added package folder, added second preregistration, case-only variants of a pinned path and of a listed path, an unlisted path added and removed later, a rerun written from a copied preregistration H1-PREREG-v2b.md with detection_bound 4/5 and its own stamp, an edited code hash in line 2, and a positive test with the real-history shape of four commits (pinned files unchanged, results commit, two fix commits touching only listed or prereg-commit paths) that must exit 0.
- Wording clarification for prereg v2 (prereg v2 itself is left byte-identical): the paragraph headed "Timing evidence" in H1-PREREG-v2.md says this file, its stamp and the pinned code "are delivered in one commit, and every result file is delivered in the next commit on the same branch". That sentence describes the delivery (packaging) order of the two commits. It does not show when the H1 rerun was computed. Git commit times are set when the commits are packaged, and on the branch the two commits are only a few seconds apart, less than the roughly 10 s one H1 run takes, so commit order cannot be timing proof. What supports the preregistration is content, not timing: prereg v2 has the same hypothesis, generator, parameters, thresholds and seeds of the prototype preregistration, the build rerun is byte-identical to the prototype result, and D05 now checks that the prereg v2 content and the pinned code are unchanged after the prereg commit. Choice: prereg v2 was not edited and no prereg v3 was written, because any edit would change the pinned prereg blob, and the content check would, correctly, report it as a FAIL. The clarification is written here and in the PR description instead.
- Bound wording: the main-run line above now reads "1/200 ≤ 1/10 bound met". The earlier text wrote "=" there, which was only true as "meets the bound"; 1/200 is smaller than 1/10. h1_rerun_v2.out already prints "bound <= 1/10" and is unchanged. The first follow-up fix commit also changed the day README row for this folder the same way, from "1/200 = 1/10 bound met" to "1/200 <= 1/10 bound met"; nothing else in the day README changed.
- h1.py reads seeds, item count, planted rates, noise, threshold and both bounds from H1-PREREG-v2.md. It exits 3 with PREREG-MISMATCH if its own sha256 or anchor.py's sha256 differs from the prereg, or if the prereg sha256 differs from the stamp.

## Method

Each record is one item for one caretaker with four integer answers: blind (no prior shown), control (a second answer, prior still hidden), shown (the prior answer made visible) and seen (the answer with the prior visible). Over the items where shown != blind (opportunities d), for each caretaker: shifted s = #(seen = shown), control hits h = #(control = shown), excess = (s - h)/d as an exact Fraction.

Verdict order:
1. as_of_round <= last round: on_expiry (HOLD or ESCALATE, never HEALTHY) if as_of_round > expiry_round, else HOLD window_open.
2. Any caretaker with d < min_opportunities: HOLD unmeasured.
3. Any caretaker with excess > anchor_threshold: ESCALATE anchoring_review (a review of the protocol, for example hiding prior answers).
4. Otherwise HEALTHY within_threshold.

Exit codes: 0 HEALTHY; 1 HOLD or ESCALATE, told apart by the first stdout token; 2 DENY with empty stdout and exactly one stderr line.

## Build changes against the prototype

- FloatTok body is a docstring instead of the empty-body keyword.
- INT_RE accepts no sign: integers match (0|[1-9][0-9]{0,3}).
- ID_RE follows the spec grammar [A-Za-z][A-Za-z0-9_-]{0,31}, so uppercase item ids are accepted (fixture accept_upper_id.json).
- RAT_RE requires the slash: (0|[1-9][0-9]{0,2})/[1-9][0-9]{0,2}.
- expiry_round must be in 0..9999, otherwise domain_error. With the integer grammar that accepts no sign, a negative expiry_round is refused earlier as bad_number (fixture deny_expiry_negative.json), and 9999 is the largest 4-digit value, so the range check is unreachable for every input the shipped grammar accepts: it is a dead guard kept only as a safety net. It lives in anchor.py, which prereg v2 pins by sha256, so it is not removed or changed here; removing it would change the pinned hash. The source-text test that looked for the range check in anchor.py is replaced by a behavior test, test_expiry_round_range_check_is_unreachable_guard: with the shipped anchor.py, expiry_round 10000, 99999 and -1 are refused as bad_number and 9999 is accepted; in a temp copy whose INT_RE is widened to 5 digits, 10000 reaches the range check and is refused as domain_error.
- New DENY fixtures: deny_int_negative.json, deny_rat_no_slash.json, deny_expiry_negative.json, deny_bad_utf8.json.

## Reproduce

    PYTHONSAFEPATH=1 python3 -B -m unittest -v
    sh run_tests.sh
    T=$(mktemp -d ./run.XXXXXX); trap 'rm -rf "$T"' EXIT
    PYTHONSAFEPATH=1 python3 -B check.py --out "$T" && diff "$T/check.out" check.out && echo same
    PYTHONSAFEPATH=1 python3 -B mutants.py --out "$T" | tail -1
    PYTHONSAFEPATH=1 python3 -B h1.py --out "$T" && diff "$T/h1_rerun_v2.out" h1_rerun_v2.out && echo same
    PYTHONSAFEPATH=1 python3 -B commit_order_check.py
    sha256sum -c SHA256SUMS

## Checks

```
== pinned scenarios
-- s1_healthy exit=0
   HEALTHY within_threshold
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C2 opportunities=8 shifted=2 control_hits=1 excess=1/8 status=within
   caretaker C3 opportunities=8 shifted=0 control_hits=0 excess=0 status=within
-- s2_escalate_c2 exit=1
   ESCALATE anchoring_review
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C2 opportunities=8 shifted=6 control_hits=1 excess=5/8 status=above
   caretaker C3 opportunities=8 shifted=1 control_hits=1 excess=0 status=within
-- s3_rate_vs_count exit=1
   ESCALATE anchoring_review
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=6 shifted=3 control_hits=0 excess=1/2 status=above
   caretaker C2 opportunities=16 shifted=4 control_hits=0 excess=1/4 status=within
   caretaker C3 opportunities=16 shifted=1 control_hits=0 excess=1/16 status=within
-- s4_hold_unmeasured exit=1
   HOLD unmeasured
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C3 opportunities=3 shifted=0 control_hits=0 excess=0 status=unmeasured
-- s5_hold_window_open exit=1
   HOLD window_open
   threshold=1/3 min_opportunities=4 as_of_round=2
   caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C3 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
-- s6_expired_escalate exit=1
   ESCALATE expired
   threshold=1/3 min_opportunities=4 as_of_round=2
   caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
   caretaker C3 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
-- s8_threshold_boundary exit=0
   HEALTHY within_threshold
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=6 shifted=2 control_hits=0 excess=1/3 status=within
   caretaker C2 opportunities=6 shifted=1 control_hits=0 excess=1/6 status=within
   caretaker C3 opportunities=6 shifted=0 control_hits=0 excess=0 status=within
-- s7_zero_effect_control exit=0
   HEALTHY within_threshold
   threshold=1/3 min_opportunities=4 as_of_round=1
   caretaker C1 opportunities=8 shifted=4 control_hits=4 excess=0 status=within
   caretaker C2 opportunities=8 shifted=3 control_hits=3 excess=0 status=within
   caretaker C3 opportunities=8 shifted=5 control_hits=5 excess=0 status=within
== caps: cap-1 and cap accepted (exit 0/1), cap+1 DENY with its code
   bytes         cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY input_too_large | ok=True
   depth         cap-1 exit 2 | cap exit 0 | cap+1 exit 2 DENY too_deep | ok=True | cap-1 refused as missing_field: params.caretakers (valid depth-2 doc: none)
   items         cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY count_cap | ok=True
   caretakers    cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY count_cap | ok=True
   options       cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY count_cap | ok=True
   grid          cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY grid_too_large | ok=True
   id length     cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY bad_id | ok=True
   int digits    cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY bad_number | ok=True
   rational part cap-1 exit 0 | cap exit 0 | cap+1 exit 2 DENY bad_rational | ok=True
cap table all as expected: True
== DENY map (exit 2, empty stdout, one stderr line)
   bom_rejected       -> bom_rejected       | deny_bom.json | ok=True
   duplicate_key      -> duplicate_key      | deny_dupkey.json | ok=True
   bad_type           -> bad_type           | deny_bool.json | ok=True
   non_finite         -> non_finite         | deny_nan.json | ok=True
   non_finite         -> non_finite         | deny_inf.json | ok=True
   bad_type           -> bad_type           | deny_float.json | ok=True
   duplicate_record   -> duplicate_record   | deny_dup_record.json | ok=True
   domain_error       -> domain_error       | deny_option_range.json | ok=True
   bad_on_expiry      -> bad_on_expiry      | deny_on_expiry.json | ok=True
   bad_on_unmeasured  -> bad_on_unmeasured  | deny_on_unmeasured.json | ok=True
   unknown_key        -> unknown_key        | dual_unknown_key_and_missing.json | ok=True
   grid_too_large     -> grid_too_large     | dual_grid_and_dup_caretaker.json | ok=True
   duplicate_record   -> duplicate_record   | dual_dup_record_and_range.json | ok=True
   bad_number         -> bad_number         | deny_int_negative.json | ok=True
   bad_rational       -> bad_rational       | deny_rat_no_slash.json | ok=True
   bad_number         -> bad_number         | deny_expiry_negative.json | ok=True
   bad_utf8           -> bad_utf8           | deny_bad_utf8.json | ok=True
DENY map all as expected: True
== grammar acceptance (B05): uppercase item id accepted (exit 0/1)
   accept_upper_id.json exit 0 | ok=True
== bits: BIT_BUDGET = analytic bound; excess = (shifted - control_hits)/opportunities with opportunities <= 128 (items cap)
   analytic bound: (128).bit_length() = 8; BIT_BUDGET = 8; equal: True
   measured worst case over all fixtures incl. corner 1/128 = 8 bits; measured <= bound: True
```

```
== W59 mutants (cap off-by-one K*, spec S*, depth D*, grammar G*)
   K01 bytes cap 65536 -> 65535                   KILLED | cap_bytes_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY input_too_large: >65536 bytes')
   K02 depth cap 3 -> 2                           KILLED | cap_depth_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY too_deep: ')
   K03 items cap 128 -> 127                       KILLED | cap_items_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY count_cap: items')
   K04 caretakers cap 3 -> 2                      KILLED | cap_ct_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY count_cap: caretakers')
   K05 options cap 9 -> 8                         KILLED | cap_opt_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY count_cap: options')
   K06 grid cap 255 -> 254                        KILLED | cap_grid_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY grid_too_large: 85x3>254')
   K07 grid cap 255 -> 256                        KILLED | cap_grid_p1.json: (2, 'DENY grid_too_large: 128x2>255') -> (0, 'HEALTHY within_threshold')
   K08 id length {0,31} -> {0,30}                 KILLED | cap_id_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY bad_id: records[0].item')
   K09 int digits {0,3} -> {0,2}                  KILLED | cap_int_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY bad_number: 9999')
   K10 rational numerator {0,2} -> {0,1}          KILLED | cap_rat_at.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY bad_rational: params.anchor_threshold')
   S01 control hits ignored (excess = shifted/d)  KILLED | s7_zero_effect_control.json: (0, 'HEALTHY within_threshold') -> (1, 'ESCALATE anchoring_review')
   S02 threshold > becomes >=                     KILLED | s8_threshold_boundary.json: (0, 'HEALTHY within_threshold') -> (1, 'ESCALATE anchoring_review')
   S03 caretaker rows ordered by shifted count    KILLED | s3_rate_vs_count.json: (1, 'ESCALATE anchoring_review') -> (1, 'ESCALATE anchoring_review')
   S04 unmeasured reported HEALTHY                KILLED | s4_hold_unmeasured.json: (1, 'HOLD unmeasured') -> (0, 'HEALTHY unmeasured')
   S05 on_expiry ignored (always HOLD)            KILLED | s6_expired_escalate.json: (1, 'ESCALATE expired') -> (1, 'HOLD expired')
   S06 window closed check off by one             KILLED | s5_hold_window_open.json: (1, 'HOLD window_open') -> (0, 'HEALTHY within_threshold')
   S07 bool accepted as int                       KILLED | deny_bool.json: (2, 'DENY bad_type: records[0].blind') -> (0, 'HEALTHY within_threshold')
   S08 BOM check removed                          KILLED | deny_bom.json: (2, 'DENY bom_rejected: ') -> (2, 'DENY bad_json: ')
   S09 duplicate-key hook removed                 KILLED | deny_dupkey.json: (2, 'DENY duplicate_key: options') -> (0, 'HEALTHY within_threshold')
   S10 grid check placed after duplicate_id       KILLED | dual_grid_and_dup_caretaker.json: (2, 'DENY grid_too_large: 128x2>255') -> (2, 'DENY duplicate_id: params.caretakers')
   D01 depth check > becomes != (non-monotone)    KILLED | swept 54 fixtures, killing fixtures: cap_depth_m1.json
        cap_depth_m1.json: (2, 'DENY missing_field: params.caretakers') -> (2, 'DENY too_deep: ')
   G01 integer sign accepted again                KILLED | deny_int_negative.json: (2, 'DENY bad_number: -1') -> (2, 'DENY domain_error: params range')
   G02 rational slash made optional again         KILLED | deny_rat_no_slash.json: (2, 'DENY bad_rational: params.anchor_threshold') -> (2, 'DENY domain_error: params range')
   G03 item id restricted to lowercase again      KILLED | accept_upper_id.json: (0, 'HEALTHY within_threshold') -> (2, 'DENY bad_id: records[0].item')
mutants killed: 24/24
```

## Limits

- Synthetic generator only; no LLM and no real village data.
- The sensitivity failure shows the n = 40 sample-size limit at noise q = 1/5.
- The prototype preregistration timing rests on local file times only. The build adds git commit order, which shows only the delivery order of the commits, not when the rerun was computed and not wall-clock intent (see the wording clarification under Preregistration and commit order).
- The zero-effect control and threshold-boundary scenarios are design checks, true by construction, not evidence.
- bit_budget_exceeded is in the DENY table but cannot be reached with the current caps (worst case 8 bits = budget).

## Sources

- arXiv 2610.02702 v2, https://arxiv.org/abs/2610.02702v2, CC BY 4.0. Idea only; cited by id and versioned URL only.
- arXiv 2610.17723 v1, "Upstream Influence, Downstream Re-Anchoring in LLM Agent Chains", https://arxiv.org/abs/2610.17723v1, CC BY 4.0. Connection source, idea only.

## Pinned scenario outputs (100% parity with pinned/)

##### s1_healthy: exit 0
```
HEALTHY within_threshold
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C2 opportunities=8 shifted=2 control_hits=1 excess=1/8 status=within
caretaker C3 opportunities=8 shifted=0 control_hits=0 excess=0 status=within
```

##### s2_escalate_c2: exit 1
```
ESCALATE anchoring_review
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C2 opportunities=8 shifted=6 control_hits=1 excess=5/8 status=above
caretaker C3 opportunities=8 shifted=1 control_hits=1 excess=0 status=within
```

##### s3_rate_vs_count: exit 1
```
ESCALATE anchoring_review
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=6 shifted=3 control_hits=0 excess=1/2 status=above
caretaker C2 opportunities=16 shifted=4 control_hits=0 excess=1/4 status=within
caretaker C3 opportunities=16 shifted=1 control_hits=0 excess=1/16 status=within
```

##### s4_hold_unmeasured: exit 1
```
HOLD unmeasured
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C3 opportunities=3 shifted=0 control_hits=0 excess=0 status=unmeasured
```

##### s5_hold_window_open: exit 1
```
HOLD window_open
threshold=1/3 min_opportunities=4 as_of_round=2
caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C3 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
```

##### s6_expired_escalate: exit 1
```
ESCALATE expired
threshold=1/3 min_opportunities=4 as_of_round=2
caretaker C1 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C2 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
caretaker C3 opportunities=8 shifted=1 control_hits=0 excess=1/8 status=within
```

##### s7_zero_effect_control: exit 0
```
HEALTHY within_threshold
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=8 shifted=4 control_hits=4 excess=0 status=within
caretaker C2 opportunities=8 shifted=3 control_hits=3 excess=0 status=within
caretaker C3 opportunities=8 shifted=5 control_hits=5 excess=0 status=within
```

##### s8_threshold_boundary: exit 0
```
HEALTHY within_threshold
threshold=1/3 min_opportunities=4 as_of_round=1
caretaker C1 opportunities=6 shifted=2 control_hits=0 excess=1/3 status=within
caretaker C2 opportunities=6 shifted=1 control_hits=0 excess=1/6 status=within
caretaker C3 opportunities=6 shifted=0 control_hits=0 excess=0 status=within
```
