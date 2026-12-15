#!/bin/sh
# W56 test runner: unit tests, then the mutant suite. POSIX sh, Python 3 stdlib only.
cd "$(dirname "$0")" || exit 2
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
status=0
out=$(python3 -B -m unittest discover -v -s . -p 'test_*.py' 2>&1) || status=1
printf '%s\n' "$out" | sed -e 's/^\(Ran [0-9]* tests*\) in [0-9.]*s$/\1/'
out=$(python3 -B mutants.py 2>&1) || status=1
printf '%s\n' "$out"
echo "bytecode dirs: $(find . -name __pycache__ | wc -l | tr -d ' ')"
echo "run_tests status: $status"
exit $status
