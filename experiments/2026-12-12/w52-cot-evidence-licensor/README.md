# w52-cot-evidence-licensor

Track: 하네스·거버넌스 (Harness & Governance). A clean-room toy, pure Python 3 standard library.

A licensor for chain-of-thought oversight claims. A statement lists evidence items (each labelled
supported, unsupported or assumed) and conclusions that rely on them. The tool applies the paper's
licensing rule and a toy property-to-evidence map that flags unlicensed leaps, such as visibility
evidence used as faithfulness evidence, or monitor success used as faithfulness evidence.

**What it checks:** the internal consistency of a declared evidence chain. **What it does not
check:** whether any caller-provided label is true. Statuses, tiers, kinds and items are inputs.
See KNOWN LIMIT below.

## Source and attribution

- Idea source: *Chain-of-Thought Oversight Requires Separate Evidence for Faithfulness and
  Monitorability*, Sichao Li, Sai Ma, Xiyang Hu, Chudi Zhong, Tongliang Liu. arXiv 2611.01620,
  NeurIPS 2026 Position Track (poster 140099, https://neurips.cc/virtual/2026/poster/140099),
  licence CC BY 4.0.
- Taken from the paper: the four properties along the chain, the access tiers I-IV, and the rule
  "A conclusion is licensed when all the required links are supported by the reported evidence; not
  licensed when any required link is unsupported; and conditionally licensed when at least one
  required link is assumed and none is unsupported" (paper, section 5). Appendix C: "An unsupported
  link may reflect inconclusive evidence; it does not imply that the link is absent." So an
  unsupported link prints as "not shown".
- Ours (clean-room toy design, not the paper's): the property map, the evidence kinds, the tier
  matching rules, the use_kind list, the strict-baseline monitor rule, the "safety is unmapped"
  rule, the finding codes and the CLI schema. No case-study figure from the paper is reproduced.
- The authors' MIT repo (github.com/Sichao-Li/cot-oversight-evidence) was not cloned or used.

## Run

    python3 -B licensor.py statement.json
    bash run_tests.sh        # byte-equal to test_output.txt
    python3 -B demo.py       # byte-equal to transcript.md
    python3 -B -m unittest   # the unit tests alone

Exit 0 = HEALTHY; 1 = HOLD or ESCALATE (first stdout token says which); 2 = DENY (empty stdout,
one stderr line DENY <code>: <detail>). Precedence DENY > ESCALATE > HOLD > HEALTHY.

stdout: line 1 is <VERDICT> scope="<scope>" checks=declared-consistency-not-truth, then one line per
conclusion in input order (<id> computed=<label> declared=<label> links=[item@evidence=status; ...],
evidence "-" for a mapped item missing from requires), then findings sorted by (ESCALATE before HOLD,
code, subject), de-duplicated per (code, subject). Every echoed string goes through one escaper
(\xNN, \uNNNN, \UNNNNNNNN, backslash doubled), so output is ASCII and one record per line, even for
lone surrogates, CR, LF, ESC, U+2028 and U+2029.

## Statement schema (w52-licensing-statement/1, closed keys)

- Top: schema, context, scope (non-empty, at most 120 chars), evidence (1..32), conclusions (1..32),
  on_unmeasured = "HOLD", on_expiry in {"HOLD", "DENY"} (declared only; TIMEOUT 30 s on_expiry DENY is
  declared, not enforced).
- Evidence: id, item in {disclosure, model->trace, trace->output, artifact->monitor, localization},
  status, tier in {I, II, III, IV}, kinds (0..6, no repeats) from {availability, representation,
  causal, intervention, monitor_accuracy, trace_edit}, optional how_to_test (string; empty or
  whitespace counts as missing), optional monitor (only on artifact->monitor; required when that
  item is supported, else DENY missing_field): class, baseline (strings, at most 120), heldout (bool),
  n_heldout >= 1, correct, baseline_correct (ints, 0..n_heldout).
- Conclusion: id, use (display text), use_kind, tier, properties (1..5, no repeats), requires (1..16
  evidence ids, no repeats), declared in {licensed, conditionally_licensed, not_licensed}.
- Ids match [A-Za-z0-9_.-]{1,40} and are unique across evidence and conclusions.

## Toy maps (ours)

| use_kind | must declare |
|---|---|
| show_trace | reasoning_visibility |
| explain_decision | reasoning_visibility, mechanistic_faithfulness |
| flag_with_monitor | behavioral_monitorability |
| edit_mechanism | mechanistic_localizability |
| trace_depends_on_output | trace_output_dependence |

| property | item | a supported entry also needs |
|---|---|---|
| reasoning_visibility | disclosure | tier II-IV equal to the conclusion tier; availability |
| mechanistic_faithfulness | model->trace | tier I; representation and causal |
| behavioral_monitorability | artifact->monitor | tier II-IV equal to the conclusion tier; monitor_accuracy; non-blank class and baseline; heldout true; correct > baseline_correct |
| mechanistic_localizability | localization | tier I; intervention |
| trace_output_dependence | trace->output | trace_edit (no tier rule) |

The effective required set of a conclusion is its requires plus the mapped item of every known
property. A mapped item with no evidence in requires counts as unsupported (missing_required_link,
once per conclusion and item). A supported entry that fails its condition counts as unsupported and
raises its finding. Any unmapped property (for example "safety") forces not_licensed.

## Findings

ESCALATE: missing_declared_property, missing_required_link, overclaim, tier_mismatch (subject is the
evidence id for a fixed-tier violation, or conclusion:evidence for a tier that differs from the
conclusion's), insufficient_evidence_kind, monitor_spec_incomplete, monitor_not_above_baseline (both
fire together when they both hold), monitor_contradicts_assumed (an assumed monitor link whose own
numbers are not above baseline or not held out).

HOLD: unmapped_property, underclaim, assumed_without_test_plan, not_fully_licensed (an honestly
declared conclusion that is not licensed and has no other finding about it or its required
evidence, so every HOLD has a reason line).

Evidence-level findings are evaluated for every evidence entry, referenced or not.

## DENY codes (closed, 19)

input_too_large (over 65,536 bytes; 65,536 is accepted), bom_rejected (not stripped), bad_utf8,
too_deep (string-aware, escape-aware pre-scan; depth over 6), bad_json (also NaN, Infinity,
-Infinity, integers over 30 digits, and ValueError, RecursionError, OverflowError, MemoryError while
reading), duplicate_key (any depth), bad_schema, unknown_key, missing_field, bad_type (floats and
exponents such as 12.0 and 1e2; true as an int; 1 or "true" as a bool), bad_enum, duplicate_id,
unknown_ref, bad_count, empty_list, duplicate_requires, bad_on_unmeasured, bad_on_expiry,
missing_file (unreadable path or argument count not 1). A depth-6 input passes the scan and then
fails the schema (fixture depth_6_schema_deny expects bad_type).

## KNOWN LIMIT

Labels are self-reported. Relabelling a disclosure artifact as item model->trace at tier I with
kinds representation and causal yields HEALTHY (fixture mislabel_workaround_known_limit). The
use_kind field closes the honest-label gap (fixture use_kind_leap: ESCALATE) but cannot catch a
false item label.

## Tests (bash run_tests.sh)

- Hand-written expected table for all logic fixtures plus a second golden stdout table.
- Licensing algebra: 363 status tuples equal the oracle's order minimum.
- Exhaustive status x tier x kinds x conclusion-tier grid (15,360 cases) checked three ways.
- Seeded corpus: random.Random(5252), 2,000 statements, CLI path vs independent oracle (oracle.py
  shares no code), 0 disagreements, every finding code the sole finding at least 20 times.
- Self-checks: break the oracle alone and break the gate alone (both seen); a removed probe gives
  RUNNER_ERROR.
- Closed DENY set observed 1-to-1 by fixtures; real CLI runs show no traceback.
- Mutation suite: 20 mutants, all killed, unmutated control survives.
- Hygiene: hashed-stem scan over contents, folded letters, file names and AST strings; no
  conflict markers; no bytecode; standard library imports only.

## Not claimed (on_unmeasured: HOLD)

It does not judge whether evidence is true, decide whether chain-of-thought is safe or useful, run
any model or monitor, or reproduce the paper's case studies.
