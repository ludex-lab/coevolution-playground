"""Deterministic fold demo: both suites' verdict tables, one after the other.

Runs stale-cert/demo.py and field-check/demo.py in child `python3 -B`
processes with TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}. Its stdout is
committed as verdicts.md. Exit 0 only when both demos exit 0; a timeout or any
other exit is DENY (exit 2, one stderr line).
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
SUITES = ("stale-cert", "field-check")


def main():
    parts = []
    for suite in SUITES:
        try:
            proc = subprocess.run([sys.executable, "-B", "demo.py"], cwd=os.path.join(HERE, suite),
                                  capture_output=True, text=True, timeout=TIMEOUT["seconds"])
        except subprocess.TimeoutExpired:
            sys.stderr.write("DENY timeout: %s demo over %ds (on_expiry=%s)\n"
                             % (suite, TIMEOUT["seconds"], TIMEOUT["on_expiry"]))
            return 2
        if proc.returncode != 0:
            sys.stderr.write("DENY demo_failed: %s demo exit %d\n" % (suite, proc.returncode))
            return 2
        parts.append("## %s\n\n%s" % (suite, proc.stdout))
    sys.stdout.write("# w40-fold-171-172-lows: verdicts\n\n" + "\n".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
