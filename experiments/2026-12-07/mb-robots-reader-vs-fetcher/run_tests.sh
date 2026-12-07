#!/bin/bash
# Run from the repository root:  bash experiments/2026-12-07/mb-robots-reader-vs-fetcher/run_tests.sh
# Every command uses system python3 -B, stdlib only, offline, and writes no file.
# The recorded output is test_output.txt. Exit 0 only when every check below holds.
R=experiments/2026-12-07/mb-robots-reader-vs-fetcher
PY="python3 -B"
export LC_ALL=C
FAIL=0
echo "TIMEOUT={\"seconds\":300,\"on_expiry\":\"DENY\"}"

# the four inputs of one fixture directory, in gate order
files() { echo "$1/robots.json $1/registry.json $1/log.json $1/declared.json"; }

echo "== unittest"
UT=$($PY $R/test_robots_gate.py 2>&1); UTRC=$?
printf '%s\n' "$UT" | sed -E 's/ in [0-9.]+s$//'
echo "unittest exit=$UTRC"; [ $UTRC -eq 0 ] || FAIL=1

echo "== demo twice, byte compare, and equal to transcript.md"
$PY $R/demo.py > /dev/null; RC=$?; echo "demo exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/demo.py) <($PY $R/demo.py) && echo "cmp demo run1 run2: identical" || FAIL=1
cmp <($PY $R/demo.py) $R/transcript.md && echo "cmp demo transcript.md: identical" || FAIL=1

echo "== valid sets: exit 0, output twice"
for v in plants edges; do
  F=$(files $R/fixtures/valid/$v)
  $PY $R/robots_gate.py $F > /dev/null; RC=$?; echo "valid/$v exit=$RC"; [ $RC -eq 0 ] || FAIL=1
  cmp <($PY $R/robots_gate.py $F) <($PY $R/robots_gate.py $F) && echo "cmp valid/$v run1 run2: identical" || FAIL=1
  $PY $R/robots_gate.py $F | grep -E '^(rows|A/B splits|unknown|RESULT)'
done

echo "== mismatch fixtures: exit 1"
P=$R/fixtures/valid/plants
for d in $R/fixtures/mismatch/*/; do
  n=$(basename $d)
  $PY $R/robots_gate.py $P/robots.json $P/registry.json $P/log.json ${d}declared.json > /dev/null; RC=$?
  echo "$n: exit=$RC"; [ $RC -eq 1 ] || FAIL=1
done

echo "== DENY fixtures: exit 2, empty stdout, one stderr line"
for d in $R/fixtures/deny/*/; do
  n=$(basename $d)
  F=$(files ${d%/})
  $PY $R/robots_gate.py $F > /dev/null 2>&1; RC=$?
  SO=$($PY $R/robots_gate.py $F 2> /dev/null | wc -c | tr -d ' ')
  SE=$($PY $R/robots_gate.py $F 2>&1 > /dev/null)
  NL=$(printf '%s\n' "$SE" | wc -l | tr -d ' ')
  echo "$n: exit=$RC stdout_bytes=$SO stderr_lines=$NL $(printf '%s' "$SE" | cut -d: -f1)"
  [ $RC -eq 2 ] && [ "$SO" = 0 ] && [ "$NL" = 1 ] || FAIL=1
done

echo "== mutants (control first), output twice, equal to mutants_output.txt"
$PY $R/mutants.py > /dev/null; RC=$?; echo "mutants exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/mutants.py) <($PY $R/mutants.py) && echo "cmp mutants run1 run2: identical" || FAIL=1
cmp <($PY $R/mutants.py) $R/mutants_output.txt && echo "cmp mutants mutants_output.txt: identical" || FAIL=1
$PY $R/mutants.py | tail -n 1

echo "== SHA256SUMS"
(cd $R && sha256sum -c --quiet SHA256SUMS) && echo "sha256sum -c: OK ($(wc -l < $R/SHA256SUMS | tr -d ' ') files)" || FAIL=1
N=$(find $R -name '__pycache__' -o -name '*.pyc' | wc -l | tr -d ' '); echo "pyc/__pycache__: $N"; [ "$N" = 0 ] || FAIL=1

echo "run_tests exit=$FAIL"
exit $FAIL
