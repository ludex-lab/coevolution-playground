#!/bin/bash
# Run from the repository root:  bash experiments/2026-12-09/w48-role-split-explore-floor/run_tests.sh
# Every command uses system python3 -B, stdlib only, offline, and writes no file.
# The recorded output is test_output.txt. Exit 0 only when every check below holds.
R=experiments/2026-12-09/w48-role-split-explore-floor
PY="python3 -B"
export LC_ALL=C
FAIL=0
echo "TIMEOUT={\"seconds\":60,\"on_expiry\":\"DENY\"}"

echo "== unittest (python3 -B -m unittest discover)"
UT=$($PY -m unittest discover -s $R -t $R 2>&1); UTRC=$?
printf '%s\n' "$UT" | sed -E 's/ in [0-9.]+s$//'
echo "unittest exit=$UTRC"; [ $UTRC -eq 0 ] || FAIL=1

echo "== demo twice, byte compare, and equal to transcript.md"
$PY $R/demo.py > /dev/null; RC=$?; echo "demo exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/demo.py) <($PY $R/demo.py) && echo "cmp demo run1 run2: identical" || FAIL=1
cmp <($PY $R/demo.py) $R/transcript.md && echo "cmp demo transcript.md: identical" || FAIL=1

echo "== robustness sweep: output equal to robustness_output.txt"
$PY $R/robustness.py > /dev/null; RC=$?; echo "robustness exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/robustness.py) $R/robustness_output.txt && echo "cmp robustness robustness_output.txt: identical" || FAIL=1

echo "== CLI exits on the declared tables"
check() { want=$1; shift; (cd $R && $PY monitor.py "$@" > /dev/null 2>&1); rc=$?; echo "$* -> exit=$rc (want $want)"; [ $rc -eq $want ] || FAIL=1; }
check 0 fixtures/plant/scenario.json fixtures/plant/declared.json
check 0 fixtures/control_sharing_off/scenario.json fixtures/control_sharing_off/declared.json
check 0 fixtures/voluntary_narrowing/scenario.json fixtures/voluntary_narrowing/declared.json
check 1 fixtures/plant/scenario.json fixtures/plant/declared_wrong_step.json
check 1 fixtures/voluntary_narrowing/scenario.json fixtures/voluntary_narrowing/declared_as_alarm.json
N=$(cd $R && $PY sim.py fixtures/plant/scenario.json 1 | wc -l | tr -d ' '); echo "sim.py trace lines (seed 1): $N"; [ "$N" = 240 ] || FAIL=1

echo "== DENY fixtures: exit 2, empty stdout, one stderr line"
for d in $R/fixtures/deny/*/; do
  n=$(basename $d)
  TOOL=$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['argv'][0])" ${d}cmd.json)
  ARGS=$($PY -c "import json,sys; print(' '.join(json.load(open(sys.argv[1]))['argv'][1:]))" ${d}cmd.json)
  SO=$(cd $d && $PY ../../../$TOOL.py $ARGS 2> /dev/null | wc -c | tr -d ' ')
  SE=$(cd $d && $PY ../../../$TOOL.py $ARGS 2>&1 > /dev/null)
  (cd $d && $PY ../../../$TOOL.py $ARGS > /dev/null 2>&1); RC=$?
  NL=$(printf '%s\n' "$SE" | wc -l | tr -d ' ')
  echo "$n: exit=$RC stdout_bytes=$SO stderr_lines=$NL $(printf '%s' "$SE" | cut -d: -f1)"
  [ $RC -eq 2 ] && [ "$SO" = 0 ] && [ "$NL" = 1 ] && [ "$(printf '%s' "$SE" | cut -d: -f1)" = "DENY ${n%%__*}" ] || FAIL=1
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
