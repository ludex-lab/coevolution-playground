#!/usr/bin/env bash
# Every check for w50-rule-sunset-quota. Output is pinned in test_output.txt.
# Works from any directory, e.g. the repository root:
#   bash experiments/2026-12-11/w50-rule-sunset-quota/run_tests.sh
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
export PYTHONDONTWRITEBYTECODE=1

echo "== w50-rule-sunset-quota run_tests.sh =="

echo "-- unittest"
python3 -B - <<'PY'
import io, sys, unittest
suite = unittest.defaultTestLoader.discover(".", pattern="test_*.py")
per = {}
def walk(s):
    for t in s:
        if isinstance(t, unittest.TestSuite):
            walk(t)
        else:
            mod = t.id().split(".")[0]
            per[mod] = per.get(mod, 0) + 1
walk(suite)
buf = io.StringIO()
res = unittest.TextTestRunner(stream=buf, verbosity=0).run(suite)
for mod in sorted(per):
    print("unittest %s: %d tests" % (mod, per[mod]))
print("unittest: ran %d, failures=%d, errors=%d, skipped=%d" % (
    res.testsRun, len(res.failures), len(res.errors), len(res.skipped)))
if not res.wasSuccessful() or res.skipped:
    sys.stdout.write(buf.getvalue())
    sys.exit(1)
PY

echo "-- fixtures (CLI)"
for d in fixtures/*/ fixtures/deny/*/; do
  d="${d%/}"
  [ -f "$d/expect.json" ] || continue
  set +e
  out="$(python3 -B rulebook_gate.py "$d/case.json" "$d/rules.json" "$d/events.json" 2>&1)"
  code=$?
  set -e
  printf '%-36s exit=%d %s\n' "${d#fixtures/}" "$code" "$(printf '%s\n' "$out" | tail -n 1)"
done

echo "-- mutants"
python3 -B mutants.py

echo "-- demo"
python3 -B - <<'PY'
import subprocess, sys
runs = [subprocess.run([sys.executable, "-B", "demo.py"], capture_output=True, check=True).stdout for _ in range(2)]
pinned = open("transcript.md", "rb").read()
same = runs[0] == runs[1]
equal = runs[0] == pinned
print("demo: 2 runs byte-identical=%s, equal to transcript.md=%s (%d bytes)" % (same, equal, len(pinned)))
sys.exit(0 if same and equal else 1)
PY

echo "-- SHA256SUMS"
sha256sum --quiet -c SHA256SUMS
echo "sha256sum -c SHA256SUMS: OK ($(wc -l < SHA256SUMS) files)"

echo "-- bytecode"
n="$(find . -name '__pycache__' -o -name '*.pyc' | wc -l)"
echo "__pycache__/.pyc entries: $n"
[ "$n" -eq 0 ]

echo "== all checks passed =="
