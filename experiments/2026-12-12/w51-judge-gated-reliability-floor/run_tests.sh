#!/usr/bin/env bash
# Deterministic check run for w51; output must equal test_output.txt byte for byte.
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
log="$(mktemp)"
trap 'rm -f "$log"' EXIT
echo "== unittest"
if ! python3 -B -m unittest >"$log" 2>&1; then cat "$log"; exit 1; fi
sed -E 's/^(Ran [0-9]+ tests?) in [0-9.]+s$/\1/' "$log"
echo "== corpus"
python3 -B corpus.py
echo "== mutants"
python3 -B mutants.py
echo "== demo"
python3 -B demo.py >"$log"
cmp "$log" transcript.md
echo "demo run 1: byte-equal to transcript.md"
python3 -B demo.py >"$log"
cmp "$log" transcript.md
echo "demo run 2: byte-equal to transcript.md"
echo "== sha256"
sha256sum -c SHA256SUMS
echo "== done"
