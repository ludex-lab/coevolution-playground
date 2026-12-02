"""Deterministic demo: run the gate on fixtures/valid.

Prints the verdict table (committed as verdicts.md). Pass --json for JSON.
"""

import os
import sys

import decision_gate

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")


def demo_argv(extra=()):
    return ["--case", VALID] + list(extra)


if __name__ == "__main__":
    sys.exit(decision_gate.main(demo_argv(sys.argv[1:])))
