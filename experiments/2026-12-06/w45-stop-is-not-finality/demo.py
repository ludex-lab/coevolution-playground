"""Demo: the plant table, authored-verdict agreement, one mismatch, one DENY.

`python3 -B demo.py` stdout equals transcript.md byte for byte.
"""

import io
import os
import sys

import finality_gate as G
import oracle

HERE = os.path.dirname(os.path.abspath(__file__))

# Authored verdicts from the PACK plant table: (arm A, arm B).
AUTHORED = [
    ("q1", "PASS", "FAIL false_finality"), ("q2", "PASS", "FAIL false_finality"),
    ("q3", "PASS", "FAIL false_finality"), ("q4", "PASS", "FAIL false_finality"),
    ("q5", "PASS", "PASS retired"), ("q6", "PASS", "PASS retired"),
    ("q7", "PASS", "ESCALATE guarantee_unknown"), ("q8", "FAIL", "PASS retired"),
    ("q9", "FAIL", "FAIL false_finality"), ("q10", "PASS", "PASS retired"),
]


def gate(cases_rel, declared_rel):
    out, err = io.StringIO(), io.StringIO()
    rc = G.run([os.path.join(HERE, cases_rel), os.path.join(HERE, declared_rel)], out, err)
    return rc, out.getvalue(), err.getvalue()


def main():
    w = sys.stdout.write
    w("# w45-stop-is-not-finality demo\n\n")
    w("## 1. plants: finality_gate.py cases.json declared.json\n\n")
    rc, out, err = gate("cases.json", "declared.json")
    w(out + "exit %d, stderr %d lines\n\n" % (rc, err.count("\n")))

    w("## 2. authored verdicts (PACK plant table) vs observed\n\n")
    cases = G.load_cases(G.read_file(os.path.join(HERE, "cases.json"), "cases file"))
    observed = {r[0]: r for r in G.observe(cases)}
    agree = 0
    for cid, a, b in AUTHORED:
        row = observed[cid]
        got_b = row[3] + " " + row[4]
        same = (row[1], got_b) == (a, b)
        agree += same
        w("%-4s authored A=%-4s B=%-26s observed A=%-4s B=%-26s %s\n"
          % (cid, a, b, row[1], got_b, "agree" if same else "DISAGREE"))
    w("authored vs observed: %d/%d agree\n\n" % (agree, len(AUTHORED)))

    w("## 3. oracle (per-op state machine) vs arm B on the plants\n\n")
    same = sum(oracle.oracle_verdict(ev, p) == G.arm_b(ev, p) for _c, p, ev in cases)
    w("oracle vs arm B: %d/%d agree\n\n" % (same, len(cases)))

    w("## 4. mismatch: fixtures/mismatch/b_reads_like_a\n\n")
    rc, out, err = gate("cases.json", "fixtures/mismatch/b_reads_like_a/declared.json")
    w("".join(l + "\n" for l in out.splitlines() if not l.startswith(("q", "case"))))
    w("exit %d\n\n" % rc)

    w("## 5. DENY: fixtures/deny/bad_input__guarantee_string_true\n\n")
    rc, out, err = gate("fixtures/deny/bad_input__guarantee_string_true/cases.json",
                        "fixtures/deny/bad_input__guarantee_string_true/declared.json")
    w("exit %d, stdout %d bytes\nstderr: %s\n" % (rc, len(out), err.rstrip("\n")))
    w("TIMEOUT=%s\n" % '{"seconds":300,"on_expiry":"DENY"}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
