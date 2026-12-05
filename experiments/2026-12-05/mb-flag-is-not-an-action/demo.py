"""Run the gate on fixtures/valid; stdout equals transcript.md."""

import os
import sys

import flag_gate

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")


def main():
    text, code = flag_gate.run(os.path.join(VALID, "rows.json"), os.path.join(VALID, "declared.json"))
    sys.stdout.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
