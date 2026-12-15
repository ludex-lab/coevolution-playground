# experiments/2026-12-15

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-debate-free-rider-deposit](mb-debate-free-rider-deposit/) | [arXiv 2612.18151](https://arxiv.org/abs/2612.18151) | Toy with a per-agent check (p_h=0.95, q=0.1): baseline unique NE is all free-rider (`FFFF`); deposit d=1.0 gives unique all-honest (`HHHH`), grid flip at d=0.60 just above d*≈0.588. Under the paper-style collective refund with the same linear payoffs the threshold is D>2, so d=1.0 still gives `FFFF`. Toy only, not a paper reproduction. |
| [w57-batang-intervention-predictions](w57-batang-intervention-predictions/) | none (clean room, synthetic fixtures) | Pre-registered caretaker predictions on a local sha256 prev-hash chain, judged HELD/FAILED/UNDECIDABLE with exact fractions; per-caretaker rows in label order, never ranked. 32 DENY codes in one table, spec mutants 18/18 killed (S12 by an open-time swap test), cap mutants 16/16 with 1 equivalent excluded, DONE-WHEN 78/78. |
| [w58-rulebook-growth-pruning](w58-rulebook-growth-pruning/) | none (clean room, synthetic fixtures) | Synthetic village rulebook event log: weekly adds, retires, active and dead rules with exact dead share, judged HEALTHY/HOLD/ESCALATE/DENY; per-caretaker rows in label order, never ranked. 29 DENY codes in one table, spec mutants 33/33 killed. Preregistered H3 FAILED: 198/200 false ESCALATE (bound 1/10). In a village doing random cleanup, retire_review fires about 99% of the time, so ESCALATE is not a usable signal there. DONE-WHEN 78/78. |

Do not merge experiment PRs without Ork review.
