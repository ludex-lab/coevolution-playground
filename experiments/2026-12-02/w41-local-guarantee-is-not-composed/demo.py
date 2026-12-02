"""Deterministic demo: run the gate on fixtures/valid and print the arm table.

The output is committed as verdicts.md.
"""

import os
import sys

import composed_gate

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")


if __name__ == "__main__":
    if sys.argv[1:]:
        sys.stderr.write("DENY bad_args: demo.py takes no arguments\n")
        sys.exit(2)
    sys.exit(composed_gate.main(["--case", VALID]))
