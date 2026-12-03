"""Deterministic demo: run the gate on fixtures/valid.

Prints the verdict table (committed as verdicts.md).
"""

import os
import sys

import grade_gate

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")

if __name__ == "__main__":
    sys.exit(grade_gate.main(["--case", VALID]))
