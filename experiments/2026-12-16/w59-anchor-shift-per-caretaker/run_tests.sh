#!/bin/sh
# W59 build test runner.
cd "$(dirname "$0")" || exit 1
PYTHONSAFEPATH=1 python3 -B -m unittest -v
