"""Demo on the synthetic issues. Writes nothing; stdout is equal to transcript.md."""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import arm_a  # noqa: E402
import reconcile  # noqa: E402

FX = os.path.join(HERE, "fixtures")


def issue_path(case):
    return os.path.join(FX, "valid", case + ".json")


def run(func, argv):
    out, err = io.StringIO(), io.StringIO()
    rc = func(argv, out, err)
    return rc, out.getvalue(), err.getvalue()


def main():
    with open(os.path.join(FX, "authored.json"), encoding="utf-8") as fh:
        runs = json.load(fh)["runs"]
    print("# w46-daily-count-reconcile: demo (SYNTHETIC issues, no network)")
    print()
    print("## 1. Arm A (naive table sum = blocks) and arm B (declared rules) on %d authored runs" % len(runs))
    print("%-4s %-28s %-15s %-6s %-33s %s" % ("run", "issue file", "declared", "A", "B", "exit"))
    agree = 0
    for r in runs:
        rc_b, out_b, _ = run(reconcile.main, [issue_path(r["issue"]),
                                              os.path.join(FX, "declared", r["declared"] + ".json")])
        rc_a, out_a, _ = run(arm_a.main, [issue_path(r["issue"])])
        verdict = out_b.split("verdict=")[1].split(" on_unmeasured")[0].strip()
        a = "OK" if rc_a == 0 else "ALARM"
        ok = (verdict == r["arm_b"] and rc_b == r["exit"] and a == r["arm_a"])
        agree += ok
        print("%-4s %-28s %-15s %-6s %-33s %d" % (r["run"], r["issue"], r["declared"], a, verdict, rc_b))
    print("authored equals observed: %d of %d" % (agree, len(runs)))
    print()
    print("## 2. One full output line per verdict")
    for case, decl in (("v02_crosslisted", "d_undeclared"), ("v05_counted_correction", "d_undeclared"),
                       ("v07_missing_story", "d_undeclared"), ("v06_text_only", "d_undeclared")):
        rc, out, _ = run(reconcile.main, [issue_path(case), os.path.join(FX, "declared", decl + ".json")])
        sys.stdout.write(out)
        print("  exit=%d" % rc)
    print()
    print("## 3. The same note, three conventions (issue 9005)")
    for decl in ("d_undeclared", "d_true", "d_false"):
        rc, out, _ = run(reconcile.main, [issue_path("v05_counted_correction"),
                                          os.path.join(FX, "declared", decl + ".json")])
        print("%-13s -> %s (exit %d)" % (decl, out.split("verdict=")[1].strip(), rc))
    print()
    print("## 4. Apostrophe forms (ASCII and entity match; the typographic one alone does not)")
    for case in ("v04_uncounted_note", "v11_entity_apostrophe", "v12_typographic_apostrophe"):
        rc, out, _ = run(reconcile.main, [issue_path(case), os.path.join(FX, "declared", "d_false.json")])
        print("%-28s -> %s (exit %d)" % (case, out.split("verdict=")[1].strip(), rc))
    print()
    print("## 5. Bad input: exit 2, empty stdout, one stderr line")
    for name in ("bad_count__true", "unknown_key__row", "bad_timeout__expiry", "missing_input__declared"):
        d = os.path.join(FX, "deny", name)
        rc, out, err = run(reconcile.main, [os.path.join(d, "issue.json"), os.path.join(d, "declared.json")])
        print("exit=%d stdout_bytes=%d %s" % (rc, len(out), err.strip()))


if __name__ == "__main__":
    main()
