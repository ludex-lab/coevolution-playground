"""Deterministic demo: run the gate on fixtures/valid and print the arm table.

The output is committed as verdicts.md.
"""

import sys

import precision_gate

if __name__ == "__main__":
    if sys.argv[1:]:
        sys.stderr.write("DENY bad_input: demo.py takes no arguments\n")
        sys.exit(2)
    sys.exit(precision_gate.main([]))
