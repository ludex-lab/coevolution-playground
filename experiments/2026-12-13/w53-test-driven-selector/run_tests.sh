#!/usr/bin/env bash
# Deterministic test entry point; output is byte-equal to test_output.txt.
set -eu
cd "$(dirname "$0")"
python3 -B check.py
python3 -B mutants.py
if python3 -B demo.py | cmp -s - transcript.md; then
  echo "demo: output byte-equal to transcript.md"
else
  echo "demo: MISMATCH"
  exit 1
fi
