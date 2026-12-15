# Lab Dig 2 W57 PACK: w57-batang-intervention-predictions (pre-registered caretaker predictions on a local sha256 prev-hash chain (no keys))

- Desk: Ork / Lab Dig 2, owner JJ. Batang village (Living Laboratory; Autonomy · Care · Verification). Research only: no PR, no repo writes, no messages.
- Revision after the reviewer's prebuild NO-GO (0 CRITICAL, 3 HIGH). The reviewer's verdict sha256 `345f81dd…3624` was checked and matches. The old pack folder was only read and copied from, never modified.
- Prototype: `raw/proto.py` (stdlib, `python3 -B`). Drivers: `raw/check.py --out DIR` and `raw/mutants.py --out DIR`. Both refuse to write inside the pack (F10).
- Synthetic fixtures only; caretakers are labelled C1/C2/C3. No model calls, no network.

## 0. Changes since prebuild

| finding | severity | fix in this revision |
|---|---|---|
| F1 l*dger / p*rmit wording | HIGH | New slug and folder `w57-batang-intervention-predictions` (D1). The chain is described as a "local sha256 prev-hash chain (no keys)". The old prior-art capture that contained those stems was not copied. |
| F2 gate missed 4 stems | HIGH | `raw/banned_stems.txt` now has the 14 stems. `raw/stem_scan.py` adds the folded three-letter token check, counting only in-word hits as the reviewer defines them. DONE-WHEN has a canon check for the stem list. |
| F3 tail truncation undetected | HIGH | Optional `--expect-count N` and `--expect-tip HEX`; a mismatch gives DENY `truncated` (D3). Without them, H1 is narrowed to edits, deletions and reorders inside the chain, and the undetected cases are stated plainly and shown by fixtures. |
| F4 grid over-fixture not cap+1 | MEDIUM | cap_grid_over = 43×6 = 258, plus cap_grid_under = 51×5 = 255. The reviewer's grid-263 mutant is killed (raw/mutants.out). Grid-257 (C08) is an equivalent mutant: 257 is prime, so no input with records ≤ 64 reaches it, and only the DENY detail text changed. It is marked EQUIVALENT and excluded (R2 D3). |
| F5 no cap−1 fixtures; denominator-only rational mutant | MEDIUM | cap−1 fixtures for bytes, records, observations and grid; cap_rat_den_over (999/1000) gives bad_rational; the caretakers cap+1 has its own fixture. |
| F6 spec and cap mutants not run | MEDIUM | raw/mutants.py runs all 16 spec mutants (S14 split into 3 sub-runs) and the reviewer's 17 cap mutants (C08 equivalent, excluded); results are in raw/mutants.out. |
| F7 DENY priority ambiguities | MEDIUM | One priority table. New codes `bad_kind` and `window_before_intervention` remove the double positions. Stage 8 order is fixed as bad_schema, unknown_key, missing_field, bad_type, bad_kind. One dual-DENY fixture per tie (9 fixtures). |
| F8 BIT_BUDGET 128 too loose | LOW | BIT_BUDGET = 32 = analytic bound. |
| F9 no caretaker registry | LOW | `params.caretakers` registry (1..3 labels) and new DENY `unknown_caretaker`. |
| F10 check rewrote raw/ in place; system temp dir use | LOW | Both drivers write only to `--out DIR` and refuse a DIR inside raw/. DONE-WHEN uses `mktemp -d ./run.XXXXXX` (an explicit directory inside the pack folder, removed after the row) and diffs against raw/ (R2 D4). |
| F11 rename proposal differed | LOW | D1 slug adopted. |
| F13 no DONE-WHEN row for H4 | INFO | Fixture `h4_rate_order_differs.json` plus H4 rows in DONE-WHEN. |
| F12, F14, F15 | INFO | No change needed. |

R2 conditions applied before the first commit:

- **D1:** S12 is non-equivalent, killed only by the dynamic test. raw/mutants.py swaps the input path right after os.open returns (A: regular file to FIFO; B: FIFO holding valid JSON to regular file). Spec mutants are now 18/18 killed. The fd-based check at proto.py line 53 is unchanged.
- **D2:** stage 6 uses **position order** (documented in 2.7a), not code order. The four counterexamples are pinned as raw/stage6/*.json with DONE-WHEN rows.
- **D3:** a mutant counts as killed only when the exit code or the DENY code changes; for non-DENY runs a stdout change also counts (S07, S08 and S09 differ only in report lines). DENY detail text is ignored. C08 is EQUIVALENT and excluded: cap mutants 16/16.
- **D4:** DONE-WHEN rows 57–58 strip the trailing space with sed; rows 60 and 64 use an explicit directory inside the pack folder.
- **D5:** the code name `truncated` is unchanged (see section 7, item 2).

## 1. Motivation

Caretakers' judgments and interventions in Batang are research objects too. A caretaker who intervenes and later says "it worked" can always find a reading that agrees. Pre-registration removes that freedom: before intervening, the caretaker records the target metric, the direction, the size with a tolerance, the window in ticks, and a falsifier. After the window, an exact tool judges each prediction HELD / FAILED / UNDECIDABLE. The result is about the prediction method, never a score of a person.

## 2. Design (parity with raw/proto.py)

### 2.1 CLI

`python3 -B proto.py FILE [--expect-count N] [--expect-tip SHA256]`
- The options may come in either order, each at most once.
- N must match `(0|[1-9][0-9]{0,3})` (ASCII). The tip must match `[0-9a-f]{64}`. Anything else gives `bad_argv`.

Exit codes:
- 0: HEALTHY;
- 1: HOLD or ESCALATE, told apart by the first stdout token;
- 2: DENY, with empty stdout and one stderr line `DENY <code>: <detail>`.

### 2.2 Input (`w57-batang/1`)

- `metrics`: 1..8 IDs.
- `records`: append-only, two kinds:
  - `prediction` {kind, id, caretaker, tick, intervention, metric, direction, size, tol, start, end, falsifier, prev_sha256};
  - `intervention` {kind, id, caretaker, tick, prev_sha256}.
- `observations`: {metric, tick, value}; value is a rational or "unmeasured".
- `params`: {caretakers, now, expiry_tick, small_max, failed_band, on_unmeasured, on_expiry}.
  - `caretakers` is the registry: 1..3 distinct labels from C1..C9.
  - Every record's caretaker must be in the registry, else DENY `unknown_caretaker`.

Grammar: IDs `[a-z][a-z0-9_-]{0,31}`; caretaker `C[1-9]`; rationals `-?(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?`; JSON ints via parse_int with `(0|[1-9][0-9]{0,3})`. All use re.ASCII.

### 2.3 Chain: local sha256 prev-hash chain (no keys)

- Canonical bytes = `json.dumps(record, sort_keys=True, separators=(",",":"), ensure_ascii=True)`.
- The first record must carry prev_sha256 = `"0"*64`; each later record must carry sha256 of the previous record's canonical bytes.
- **Anchor arguments (D3):**
  - If `--expect-count` is given and differs from the number of records, DENY `truncated`.
  - If `--expect-tip` is given and differs from the chain tip (sha256 of the last record), DENY `truncated`.
  - These expectations must be held by the caller outside the file. They are not an external store or service.
- **Without anchor arguments:**
  - edits, deletions and reorders **inside** the chain give `chain_broken`;
  - removing the last record alone gives `unknown_ref`, because its prediction loses its intervention;
  - **removing a trailing prediction+intervention pair is not detected**;
  - **a full rewrite with recomputed hashes is not detected**.
  - Both undetected cases are shown in raw/check.out: each exits 0 `HEALTHY all_decided`, and each becomes `truncated` once the matching expectation is supplied.
- A prediction must precede its intervention in the file, have tick <= the intervention tick, and share its caretaker. Otherwise DENY `prediction_after_intervention`.

### 2.4 Judge rules (per prediction)

1. end > now: UNDECIDABLE (`expired` if end > expiry_tick, else `window_open`).
2. An observation at start or end is "unmeasured": UNDECIDABLE `unmeasured`.
3. An observation at start or end is absent: UNDECIDABLE `missing_observation`.
4. delta = value(end) − value(start).
   - outside_band: HELD iff |delta − expected| <= tol, where expected is +size, −size or 0.
   - wrong_sign: FAILED iff up and delta <= 0, down and delta >= 0, or flat and |delta| > tol.

### 2.5 Calibration report

For each caretaker that appears, in fixed label order:
- counts, and failed_rate = failed/(held+failed);
- size buckets zero / small (<= small_max) / large, each with held_rate.

No ranking, no ordering by rate, no number that combines caretakers.

### 2.6 Run verdict (first match wins)

1. DENY
2. any unmeasured: HOLD `unmeasured`
3. any expired: on_expiry (HOLD or ESCALATE only; never HEALTHY)
4. some caretaker's failed_rate > failed_band: ESCALATE `method_review`
5. any other UNDECIDABLE: HOLD `undecidable`
6. otherwise: HEALTHY `all_decided`

on_unmeasured must be HOLD.

### 2.7 DENY priority (the single table; closed set of 32 codes)

| stage | codes, in order |
|---|---|
| 1 argv | bad_argv |
| 2 open (O_RDONLY\|O_NONBLOCK\|O_NOFOLLOW, then fstat S_ISREG, then capped read on the same fd) | not_regular_file, io_error |
| 3 size | input_too_large |
| 4 bytes | bom_rejected, bad_utf8 |
| 5 depth (O(n) scan, brackets in strings ignored, max 3) | too_deep |
| 6 JSON parse (position order, see 2.7a) | non_finite, bad_number, duplicate_key (any depth), bad_json |
| 7 shape | bad_schema, unknown_key, missing_field, bad_type, bad_kind |
| 8 syntax | bad_id, bad_rational |
| 9 counts | count_cap (records 1..64, observations 0..256, metrics 1..8, registry size 1..3, distinct caretakers 1..3), grid_too_large (records × metrics > 256) |
| 10 identity | duplicate_id, unknown_ref, unknown_caretaker, bad_enum (direction, falsifier) |
| 11 policy | bad_on_unmeasured, bad_on_expiry |
| 12 domain | domain_error, window_before_intervention |
| 13 chain | chain_broken, prediction_after_intervention |
| 14 anchor | truncated |
| 15 arithmetic | bit_budget_exceeded |

Dual-DENY fixtures (raw/check.out, all ok):

| fixture | winner | tie |
|---|---|---|
| deny_dual_unk_and_miss | unknown_key | before missing_field |
| deny_dual_miss_and_type | missing_field | before bad_type |
| deny_dual_bad_kind_and_bad_id | bad_kind | before syntax |
| deny_dual_dupid_and_bad_direction | duplicate_id | before bad_enum |
| deny_dual_unknown_caretaker_and_bad_direction | unknown_caretaker | before bad_enum |
| deny_dual_domain_and_chain | domain_error | before chain_broken |
| deny_dual_edit_tick_after_intervention | chain_broken | before prediction_after_intervention |
| deny_dual_after_and_window_before | window_before_intervention | domain stage, before chain and order checks |
| deny_dual_truncated_and_bit | truncated | before bit_budget_exceeded (run with BIT_BUDGET lowered to 2) |

### 2.7a Stage 6 is position order, not code order

Inside stage 6 the first defect met while parsing wins. non_finite and bad_number fire at their token; duplicate_key fires when the object holding the repeated key closes; bad_json fires at the first syntax error, after which nothing later is read. The list in the table row is the order only when defects meet at the same point. Pinned counterexamples (raw/stage6/):

| fixture | input | result |
|---|---|---|
| stage6_nested_dup_before_nan | `{"a":{"x":1,"x":2},"b":NaN}` | duplicate_key |
| stage6_negative_before_nan | `{"a":-5,"b":NaN}` | bad_number |
| stage6_syntax_before_dup | `{"z":[1,,2],"a":1,"a":2}` | bad_json |
| stage6_nested_dup_before_negative | `{"a":{"x":1,"x":2},"b":-5}` | duplicate_key |

The DENY map in raw/check.out reports 29 codes exercised and "DENY map all as expected: True". The other 3 are covered elsewhere:
- grid_too_large and window_before_intervention, in the cap and dual sections;
- truncated, in the anchor section.

Total: 32 codes.

### 2.8 Caps (raw/check.out)

| cap | cap−1 | at cap | cap+1 mutant |
|---|---|---|---|
| bytes | 65535 accepted | 65536 exit 0 | 65537 input_too_large |
| depth | n/a (3 is the minimum depth of a valid document) | 3 exit 0 | 4 too_deep |
| records | 63 accepted | 64 exit 1 | 65 count_cap |
| observations | 255 accepted | 256 exit 0 | 257 count_cap |
| metrics | — | 8 exit 1 | 9 count_cap |
| caretakers (registry) | — | 3 exit 0 | 4 count_cap (cap_caretakers_over.json) |
| grid records × metrics | 51×5 = 255 accepted | 32×8 = 256 exit 1 | **43×6 = 258 grid_too_large** |
| int digits | — | 9999 exit 0 | 10000 bad_number |
| rational part | — | 999 exit 0 | 1000 bad_rational; denominator 999/1000 bad_rational |
| id length | — | 32 exit 0 | 33 bad_id |

### 2.9 Bits

- Measured worst case: **22 bits**, at corners of 64 and 32 records with 3-digit prime denominators.
- Analytic bound: **32 bits**.
- BIT_BUDGET = **32**, equal to the bound, and the measured worst case is <= the budget.

### 2.10 Oracle, invariants, mutants

- The independent integer oracle was compared on 2400 predictions with 0 mismatches.
- Invariants hold: held + failed + undecidable = predictions; observation order does not matter.
- raw/mutants.out:
  - spec mutants: **18/18 runs killed** (16 spec mutants, S14 split into 3 sub-runs). S12 is killed by the dynamic open-time swap test in both directions.
  - the reviewer's cap mutants: **16/16 killed, 1 equivalent excluded (C08, grid 257)**, including grid 263 and the denominator-only rational mutant.
  - kill rule: exit code or DENY code change (stdout change for non-DENY runs); DENY detail text ignored.
  - check.py's own 6 behavioural mutants are all killed.

## 3. Pinned scenarios (raw/pinned/<name>.out = stdout of the CLI)

| scenario | exit | first line |
|---|---|---|
| s1_healthy | 0 | HEALTHY all_decided |
| s2_escalate_method_review | 1 | ESCALATE method_review (C2 failed_rate 2/3) |
| s3_hold_unmeasured | 1 | HOLD unmeasured |
| s4_hold_window_open | 1 | HOLD undecidable |
| s5_expired_on_expiry_escalate | 1 | ESCALATE expired |
| s6_goodhart_tiny | 0 | HEALTHY all_decided |
| s7_boundary_gap_equals_tol | 0 | HEALTHY all_decided |
| h4_rate_order_differs | 1 | ESCALATE method_review; rows C1, C2, C3 with failed rates 0, 1, 1; sorting by failed rate descending would give C3, C2, C1 |

Chain heads are unchanged from the prebuild because the s1–s7 records did not change. For example, s1 is 8aa7e0a6…f12da. The params gained `caretakers`, which is outside the chain.

## 4. Falsifiable hypotheses

- **H1 (narrowed):** edits, deletions and reorders **inside** the chain give chain_broken.
  - Refuted by any such fixture that is accepted.
  - Tail truncation and a full rewrite with recomputed hashes are outside H1 and are undetected without anchor arguments.
- **H1b:** with `--expect-count` or `--expect-tip`, a tail truncation or tip change gives truncated. Refuted by an accepted mismatch.
- **H2:** a prediction after its intervention is refused even with a recomputed chain.
- **H3:** the Fraction judge equals the integer oracle.
- **H4:** caretakers are never ranked or combined. Per-caretaker rows are in fixed label order even when rates would sort differently (h4 fixture), and no rank/score/combined field appears.
- **H5:** tiny predictions are visible in the zero/small buckets.
- **H6:** no valid capped input exceeds 32 bits.

## 5. Risks

- **Tamper evidence is local and keyless.** It is a local sha256 prev-hash chain (no keys) on a local synthetic file, not a shared record service.
  - It catches accidental or casual edits, deletions and reorders inside the chain.
  - **Without anchor arguments, tail truncation and a full rewrite with recomputed hashes go undetected.** A failed prediction removed from the tail quietly improves a caretaker's calibration.
  - With anchor arguments, both are caught only if the caller kept the expected count or tip outside the file; those values can themselves be rewritten by whoever holds them.
  - A determined rewriter who also updates the caller's expectations is not stopped.
- **Goodhart:** tiny safe predictions; the bucket table makes them visible.
- **Ranking misuse:** rates are per caretaker, in label order, and escalation is worded as method review.
- **Small n:** rates over 2–3 predictions are noisy.

## 6. Prior art (Origin README grep from the prebuild; the raw capture is not shipped)

- The nearest prior work is the w17 revision contract's "Hash-chain certificate over the prefix".
- W51, W54, W55 and W56 do not record caretaker predictions with falsifiers.
- No external source is cited and no code was copied.

## 7. Top 5 reviewer pre-review

1. S12 is non-equivalent, killed only by the dynamic test (see section 8).
2. `truncated` is also raised when the expectation is wrong but the file is intact (s1 with count+1). The code name overstates the cause.
3. The registry accepts any labels C1..C9, as long as there are at most 3.
4. Anchor expectations are only as trustworthy as the caller.
5. Depth cap 3 equals the valid depth.

## 8. Unaddressed / partial

- **S12 (path stat in place of fd fstat): non-equivalent, killed only by the dynamic test.** With O_NOFOLLOW, a symlink is rejected at open before either stat runs, and for every static path stat(path) and fstat(fd) agree, so no static fixture separates them. raw/mutants.py swaps the path right after os.open returns: in A (regular file replaced by a FIFO) the original gives HEALTHY and S12 gives DENY not_regular_file; in B (FIFO holding valid JSON replaced by a regular file) the original gives DENY not_regular_file and S12 reads the FIFO and gives HEALTHY. The fd-based check at proto.py line 53 is unchanged.
- Open PRs were not checked (carried over from the prebuild).

## 9. Files

- raw/: proto.py, check.py, mutants.py, stem_scan.py, banned_stems.txt, check.out, mutants.out, fixtures/ (79), pinned/ (8), stage6/ (4).
- test_w57.py: stdlib unittest (`python3 -B -m unittest` from this folder).
- DONE-WHEN.md and SHA256SUMS.
