#!/bin/bash
# Run from the repository root:  bash experiments/2026-12-05/w44-experiment-lineage-view/run_tests.sh
# Every command uses system python3 -B, stdlib only, offline, and writes no file.
# The recorded output is test_output.txt.
R=experiments/2026-12-05/w44-experiment-lineage-view
PY="python3 -B"
echo "TIMEOUT={\"seconds\":300,\"on_expiry\":\"DENY\"}"

echo "== unittest"
UT=$($PY $R/test_lineage.py 2>&1); UTRC=$?
printf '%s\n' "$UT" | sed -E 's/ in [0-9.]+s$//'
echo "unittest exit=$UTRC"

echo "== demo twice, byte compare, and equal to transcript.md"
$PY $R/demo.py > /dev/null; echo "demo exit=$?"
cmp <($PY $R/demo.py) <($PY $R/demo.py) && echo "cmp demo run1 run2: identical"
cmp <($PY $R/demo.py) $R/transcript.md && echo "cmp demo transcript.md: identical"

echo "== real bytes (pinned copies of two landed READMEs): exit 0, output twice"
$PY $R/lineage.py $R/fixtures/real > /dev/null; echo "real exit=$?"
cmp <($PY $R/lineage.py $R/fixtures/real) <($PY $R/lineage.py $R/fixtures/real) && echo "cmp real run1 run2: identical"
echo "edges of w30-wave-chronicle:"
$PY $R/lineage.py $R/fixtures/real | grep '^w30-wave-chronicle ok '

echo "== synthetic plants: exit 0, output twice"
$PY $R/lineage.py $R/fixtures/synthetic/plants > /dev/null; echo "plants exit=$?"
cmp <($PY $R/lineage.py $R/fixtures/synthetic/plants) <($PY $R/lineage.py $R/fixtures/synthetic/plants) && echo "cmp plants run1 run2: identical"

echo "== one fixture per DENY code: exit 2, empty stdout, one stderr line"
for d in missing_input bad_json unknown_key pin_mismatch unpinned_input timeout; do
  A=""; [ -f $R/fixtures/deny/$d/args ] && A=$(cat $R/fixtures/deny/$d/args)
  $PY $R/lineage.py $R/fixtures/deny/$d $A > /dev/null 2>&1; RC=$?
  SO=$($PY $R/lineage.py $R/fixtures/deny/$d $A 2> /dev/null | wc -c | tr -d ' ')
  SE=$($PY $R/lineage.py $R/fixtures/deny/$d $A 2>&1 > /dev/null)
  echo "$d: exit=$RC stdout_bytes=$SO stderr_lines=$(printf '%s\n' "$SE" | wc -l | tr -d ' ')"
  echo "$SE"
  cmp <($PY $R/lineage.py $R/fixtures/deny/$d $A 2>&1) <($PY $R/lineage.py $R/fixtures/deny/$d $A 2>&1) && echo "cmp $d run1 run2: identical"
done

echo "== mismatch fixtures: exit 1"
for d in wrong_class missing_row extra_row row_order_swap flag_not_declared; do
  $PY $R/lineage.py $R/fixtures/mismatch/$d > /dev/null; echo "$d: exit=$?"
  cmp <($PY $R/lineage.py $R/fixtures/mismatch/$d) <($PY $R/lineage.py $R/fixtures/mismatch/$d) && echo "cmp $d run1 run2: identical"
done

echo "== mutants (control first), output twice"
$PY $R/mutants.py; echo "mutants exit=$?"
cmp <($PY $R/mutants.py) <($PY $R/mutants.py) && echo "cmp mutants run1 run2: identical"
