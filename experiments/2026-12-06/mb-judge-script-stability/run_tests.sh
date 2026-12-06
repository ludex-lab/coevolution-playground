#!/bin/bash
# Run from the repository root:  bash experiments/2026-12-06/mb-judge-script-stability/run_tests.sh
# Every command uses system python3 -B, stdlib only, offline, and writes no file.
# The recorded output is test_output.txt. Exit 0 only when every check below holds.
R=experiments/2026-12-06/mb-judge-script-stability
PY="python3 -B"
export LC_ALL=C
FAIL=0
echo "TIMEOUT={\"seconds\":300,\"on_expiry\":\"DENY\"}"

echo "== unittest"
UT=$($PY $R/test_judge_check.py 2>&1); UTRC=$?
printf '%s\n' "$UT" | sed -E 's/ in [0-9.]+s$//'
echo "unittest exit=$UTRC"; [ $UTRC -eq 0 ] || FAIL=1

echo "== demo twice, byte compare, and equal to transcript.md"
$PY $R/demo.py > /dev/null; RC=$?; echo "demo exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/demo.py) <($PY $R/demo.py) && echo "cmp demo run1 run2: identical" || FAIL=1
cmp <($PY $R/demo.py) $R/transcript.md && echo "cmp demo transcript.md: identical" || FAIL=1

echo "== valid plants: exit 0, output twice"
V="$R/fixtures/valid/cases.json $R/fixtures/valid/declared.json"
$PY $R/judge_check.py $V > /dev/null; RC=$?; echo "valid exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/judge_check.py $V) <($PY $R/judge_check.py $V) && echo "cmp valid run1 run2: identical" || FAIL=1
$PY $R/judge_check.py $V | grep -E '^(A/B split|marked PARTIAL|RESULT)'

echo "== mismatch fixtures: exit 1"
for d in $R/fixtures/mismatch/*/; do
  n=$(basename $d)
  $PY $R/judge_check.py $R/fixtures/valid/cases.json ${d}declared.json > /dev/null; RC=$?
  echo "$n: exit=$RC"; [ $RC -eq 1 ] || FAIL=1
done

echo "== DENY fixtures: exit 2, empty stdout, one stderr line"
for d in $R/fixtures/deny/*/; do
  n=$(basename $d)
  $PY $R/judge_check.py ${d}cases.json ${d}declared.json > /dev/null 2>&1; RC=$?
  SO=$($PY $R/judge_check.py ${d}cases.json ${d}declared.json 2> /dev/null | wc -c | tr -d ' ')
  SE=$($PY $R/judge_check.py ${d}cases.json ${d}declared.json 2>&1 > /dev/null)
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
