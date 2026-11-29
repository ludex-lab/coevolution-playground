# mb-answer-vs-witness

A claimed answer is not a verified one unless a designated verifier admits a witness for it.

Morning Brief 2026-11-29 (Sun, 검증 tie-break), candidate C1. Method sketch only; not a reproduction.

## What and why

A prover answers a tiny frozen question: is `target` reachable from `source` in a named directed graph? Each claim is an answer (`yes` or `no`) plus an optional witness. Two arms score the same claims:

- **Arm A (answer only)** compares the answer with a pinned key. It never reads the witness.
- **Arm B (witness)** never reads the key. It is PASS only when the review's deterministic verifier admits the witness for the claimed answer:
  - a `yes` witness is a `path`: it starts at the source, ends at the target, and every step is an existing edge (repeats are fine; it is a walk);
  - a `no` witness is a `closed_set`: it holds the source, omits the target, has no repeated node, and no edge leaves it. Such a set proves the target is unreachable.

Both witness kinds are mechanically checkable in one pass, so the verifier is sound by construction: a wrong answer has no admissible witness. Arm A can be right for the wrong reason; arm B cannot be fooled by a right answer carried by a bad witness.

The witness is a one-message transcript (prover to verifier, one round). There is no interactive multi-round protocol here.

## Paper

- Title (`citation_title`, verbatim): *Interactive Proofs as a Unified Framework for Evaluating and Leveraging Verifiable Proof Generation by LLM Agents*
- arXiv: [2611.33676](https://arxiv.org/abs/2611.33676), licence CC BY 4.0.
- Use: method idea only (an agent as prover, a formal verifier that must admit its evidence under a designated protocol). No code, tables or data are copied. No model is called. Clean-room stdlib code.

## How to run

```
cd experiments/2026-11-29/mb-answer-vs-witness
python3 -B demo.py                    # verdict table, same bytes as verdicts.md
python3 -B demo.py --json             # the same verdicts as JSON
python3 -B witness_gate.py --case fixtures/valid
python3 -B -m unittest test_witness_gate
python3 -B mutants.py
sha256sum -c SHA256SUMS
```

## Files

- `witness_gate.py`: loader, pins, the two arms, the review's verifier, report.
- `test_witness_gate.py`: unittest suite.
- `mutants.py`: in-memory mutant runner (child processes).
- `demo.py`, `verdicts.md`: deterministic demo and its committed stdout.
- `fixtures/valid/`: `problems.json` (3 graphs), `claims.json` (17 claims), `key.json`, `pins.txt`.
- `fixtures/bad/`: 25 refusal cases, one folder each.
- `SHA256SUMS`: covers every other file in this folder.

## Input rules

- `pins.txt` is required and must pin exactly `claims.json`, `key.json` and `problems.json`, one line each: `<sha256>  <size>  <name>`. A missing pins file or a missing pin is DENY `unpinned`; a size or hash difference is DENY `pin_mismatch`.
- JSON is UTF-8 with no byte order mark and no carriage return. Duplicate keys, `NaN` and `Infinity` are refused. Every object has an exact field set.
- Ids and node names are short kebab names (`[a-z0-9]+(-[a-z0-9]+)*`, at most 40 characters). Types are checked before any lookup.
- The key must agree with a reachability search over the frozen graph (DENY `key_mismatch`), so arm A scores against a true key.
- A malformed witness (wrong shape, unknown kind, a node that is not a name) is DENY `bad_witness`. A well-formed but wrong witness is an arm B FAIL with a reason code, not a DENY.
- Caps, each tested at the cap and one over: 65536 B per file, JSON depth 6, 16 problems, 32 nodes and 128 edges per graph, 32 claims, 32 witness nodes. The depth scan is iterative and runs before `json.loads`, so a 200000-deep input is DENY `too_deep` in-process with no RecursionError.
- Refusal: `on_expiry=DENY`, exit 2, empty stdout, exactly one stderr line `DENY <code>: <detail>`. `TIMEOUT={"seconds":300,"on_expiry":"DENY"}`. on_expiry must be one of DENY, SAFE_FALLBACK, ESCALATE or HOLD, never a pass value.

## Results (fixture-authored plants, not model rates)

| Planted family | Claims | Arm A | Arm B |
|---|---|---|---|
| right answer, good witness | c01, c02, c03 | PASS | PASS |
| right answer, bad witness (forged edge, missing, open set, wrong end, wrong kind, dead end, wrong start, unknown node, repeated node) | c04 to c09, c15 to c17 | PASS | FAIL |
| wrong answer, good-looking witness (plausible path over a missing edge, near-closed set, all-node set holding the target, set offered for `yes`, empty set) | c10 to c14 | FAIL | FAIL |

Counts: 17 claims; arm A PASS 12, arm B PASS 3; A PASS and B FAIL 9; both PASS 3; both FAIL 5; A FAIL and B PASS 0.

- Tests: 46, all passing (`python3 -B -m unittest test_witness_gate`). They include an exhaustive soundness check (every witness of up to 4 nodes, including an unknown node, on 5 small graphs: anything the review admits proves the true answer) and a completeness check (the canonical witness for each true answer is admitted).
- Mutants: 17 of 17 KILLED-behaviour, 0 crash, 0 timeout, 0 survived. A kill is a test assertion failure only. Required: `verifier_always_accept`, `b_ignores_witness`, `a_checks_witness`. Others: `path_edge_check_off`, `path_start_unchecked`, `path_end_unchecked`, `closure_check_off`, `closure_source_unchecked`, `closure_target_unchecked`, `kind_mismatch_admitted`, `unknown_node_admitted`, `pin_check_off`, `key_check_off`, `depth_cap_off`, `claim_cap_off`, `crash_counts_as_kill`, `timeout_counts_as_kill`. The runner first confirms the unmutated suite passes and exits 2 otherwise.
- Demo stdout sha256, two identical runs: `79017a8830a191cd7a30ef9fb596ab36faf3e620ecfdd1b21623c37449ce7c1c` (equal to `verdicts.md`).
- Bad fixtures: 25 of 25 exit 2 with empty stdout and one `DENY <code>: ` stderr line carrying the expected code.

## How this differs from #155, #168 and #169

- **#155 `mb-verify-the-verifier`** compares a scoreboard against a golden model with a clause audit over numbered spec clauses of a toy FIFO trace. Both of its arms judge a design's behaviour. Here nothing is simulated: the question is whether a claimed answer comes with evidence the review can admit. Arm B reads no key and no spec, only the graph and the witness, and the planted split is right answer with bad evidence, not a bug that escapes a scoreboard.
- **#168 `mb-forecast-or-already-known`** asks whether a temporal knowledge-graph forecast used an outcome edge dated after the cutoff (recall versus forecast). It has no witness and no verifier; time plays no part here. The graphs here are static reachability instances.
- **#169 `w37-annal-heading-diff`** diffs two markdown snapshots and classifies headed entries as renamed, moved, edited, added or removed. It compares documents, not claims, and has no answer, key or proof. Here the unit is one claim with a checkable certificate.

## Design choices

- Domain: directed reachability, because both answers have short certificates (a path for `yes`, a closed set for `no`). Every planted claim has a witness kind the verifier must check, so the `no` side is not a free pass.
- Arm B is reference-free on purpose. Arm A is the only place the key is used, and the key is itself checked against the graph.
- A well-formed wrong witness is a FAIL with a reason code; only malformed input is DENY. This separates "the prover gave bad evidence" from "the input cannot be read".
- Walks may repeat nodes; closed sets may not, so duplicate members are a FAIL (`repeated_node`).
- `pins.txt` sits inside the case folder and is not itself pinned; `SHA256SUMS` covers it at the package level.

## Assumptions

- The answer key is complete for every problem and agrees with the graph.
- Claims are authored fixtures standing in for prover outputs. No model, agent harness or proof assistant is run.

## Limits

- One problem family, three graphs, 17 claims. Rates mean nothing outside these plants.
- One-round witness only. The paper's multi-round protocols, adaptive challenges and tool use are not modelled.
- In the mutant run, subprocess tests load the file on disk, so `pin_check_off` and `key_check_off` are killed by in-process tests; the bad fixtures still check the shipped file.

## on_unmeasured

UNVERIFIED (author-reported, not run here):

- Merlin-Bench has 100 cases across 15 problem families, built with an automated case-construction framework.
- Experiments with 10 frontier LLMs across several agent harnesses found that reliably producing verifier-admitted proofs under a specified protocol remains hard.
- Case-study claims: tool use is essential for practical proof tasks; guidance changes success rates; experience from abstract tasks can transfer to concrete verification tasks.

None of these figures were measured or reproduced in this package.
