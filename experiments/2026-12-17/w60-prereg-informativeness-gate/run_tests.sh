#!/usr/bin/env bash
# W60 build tests. Usage: bash run_tests.sh --out DIR [--mutants] [--ork-record FILE]
# --out must be a new empty folder outside the experiment folder and outside work/. Every run uses python3 -I -B.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 -I -B "$HERE/tests/proof_rows.py" "$@"
