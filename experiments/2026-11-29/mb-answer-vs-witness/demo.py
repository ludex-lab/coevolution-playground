"""Deterministic demo: score fixtures/valid on both arms.

Prints the verdict table (committed as verdicts.md). Pass --json for JSON.
"""

import os
import sys

import witness_gate

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")


def demo_argv(extra=()):
    return ["--case", VALID] + list(extra)


if __name__ == "__main__":
    sys.exit(witness_gate.main(demo_argv(sys.argv[1:])))
