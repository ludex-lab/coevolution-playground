#!/bin/bash
# Run from the repository root:  bash experiments/2026-12-11/w49-phone-trace-fairness/run_tests.sh
# Every command uses system python3 -B, stdlib only, offline, and writes no file.
# The recorded output is test_output.txt. Exit 0 only when every check below holds.
R=experiments/2026-12-11/w49-phone-trace-fairness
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

echo "== play card twice, byte compare, and equal to play_card.md"
$PY $R/render_card.py > /dev/null; RC=$?; echo "render_card exit=$RC"; [ $RC -eq 0 ] || FAIL=1
cmp <($PY $R/render_card.py) <($PY $R/render_card.py) && echo "cmp render_card run1 run2: identical" || FAIL=1
cmp <($PY $R/render_card.py) $R/play_card.md && echo "cmp render_card play_card.md: identical" || FAIL=1

echo "== CLI verdicts and exits on the planted fixtures"
check() { want=$1; f=$2; OUT=$(cd $R && $PY fairness.py fixtures/$f declared.json 2> /dev/null); rc=$?; echo "$f -> exit=$rc (want $want) $OUT"; [ $rc -eq $want ] || FAIL=1; }
check 0 fair_case.json
check 0 boundary_18_items_256_worlds.json
check 1 contradiction_case.json
check 1 ambiguous_case.json
check 1 wrong_answer_case.json
check 1 tell_case.json
check 1 independent_slots_case.json
check 1 two_clue_case.json
check 1 channel_not_needed_case.json
check 1 no_three_clue_path_case.json

echo "== DENY fixtures: exit 2, empty stdout, one stderr line"
for d in $R/fixtures/deny/*/; do
  n=$(basename $d)
  ARGS=$($PY -c "import json,sys; print(' '.join(json.load(open(sys.argv[1]))['argv']))" ${d}cmd.json)
  SO=$(cd $d && $PY ../../../fairness.py $ARGS 2> /dev/null | wc -c | tr -d ' ')
  SE=$(cd $d && $PY ../../../fairness.py $ARGS 2>&1 > /dev/null)
  (cd $d && $PY ../../../fairness.py $ARGS > /dev/null 2>&1); RC=$?
  NL=$(printf '%s\n' "$SE" | wc -l | tr -d ' ')
  echo "$n: exit=$RC stdout_bytes=$SO stderr_lines=$NL $(printf '%s' "$SE" | cut -d: -f1)"
  [ $RC -eq 2 ] && [ "$SO" = 0 ] && [ "$NL" = 1 ] && [ "$(printf '%s' "$SE" | cut -d: -f1)" = "DENY ${n%%__*}" ] || FAIL=1
done
NC=$(ls $R/fixtures/deny | sed 's/__.*//' | sort -u | wc -l | tr -d ' '); echo "distinct DENY codes covered: $NC"; [ "$NC" = 20 ] || FAIL=1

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
