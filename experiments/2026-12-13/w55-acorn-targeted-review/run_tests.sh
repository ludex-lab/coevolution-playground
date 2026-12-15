#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
echo "== unit tests"
python3 -B test_targeted_review.py
echo "== mutants"
python3 -B mutants.py
echo "== demo"
python3 -B demo.py | cmp - transcript.md
echo "demo.py output byte-equal to transcript.md"
