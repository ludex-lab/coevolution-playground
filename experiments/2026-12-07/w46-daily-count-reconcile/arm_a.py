"""Arm A: the naive check. Table sum must equal the number of printed blocks, nothing else.

`python3 -B arm_a.py ISSUE.json` prints one line and exits 0 for OK, 1 for ALARM, 2 for DENY. A null count is
read as 0, cross-listings are not subtracted and notes are counted as blocks. It exists only for the A/B comparison
in the tests and the demo: arm B is reconcile.py.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import reconcile as R  # noqa: E402


def naive(issue):
    table = sum(r["count"] or 0 for r in issue["rows"])
    blocks = len(issue["blocks"])
    return {"issue": issue["issue"], "table": table, "blocks": blocks,
            "verdict": "OK" if table == blocks else "ALARM"}


def main(argv, out, err):
    if len(argv) != 1:
        err.write("DENY missing_input: need ISSUE.json\n")
        return 2
    try:
        result = naive(R.load_issue(argv[0]))
    except R.Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    out.write("issue=%d table_sum=%d blocks=%d arm_a=%s\n" % (
        result["issue"], result["table"], result["blocks"], result["verdict"]))
    return 0 if result["verdict"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
