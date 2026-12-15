#!/usr/bin/env bash
# Runs the whole check set for w52-cot-evidence-licensor; output must equal test_output.txt.
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
exec python3 -B run_all.py
