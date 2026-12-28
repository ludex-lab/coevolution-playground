#!/usr/bin/env python3
"""Fixture, boundary-cap, DENY-precedence, and --out safety suite for trace_audit.py."""

import os
import shutil
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace_audit.py")


def run_cli(args):
    proc = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT] + args,
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


def expect(name, args, exp_rc, exp_out_prefix=None, exp_err_prefix=None):
    rc, out, err = run_cli(args)
    ok = rc == exp_rc
    if exp_out_prefix is not None:
        ok = ok and out.startswith(exp_out_prefix)
    if exp_err_prefix is not None:
        ok = ok and err.startswith(exp_err_prefix) and out == "" and len(err.strip().splitlines()) == 1
    status = "OK" if ok else "FAIL"
    print(f"[{status}] {name}: rc={rc} out={out.strip()[:40]!r} err={err.strip()[:60]!r}")
    return ok


def main():
    scratch = tempfile.mkdtemp(prefix="w66_fix_")
    all_ok = True
    try:
        def fresh(tag):
            return os.path.join(scratch, tag)

        # Boundary caps: --cases (30..900, mult 3), --seed (1..2147483647), --max-q (1..5)
        cases = [
            ("c01_cases_min_m1", ["--out", fresh("c01"), "--seed", "7", "--cases", "27"], 2, None, "DENY OUT_OF_RANGE"),
            ("c02_cases_min", ["--out", fresh("c02"), "--seed", "7", "--cases", "30"], 0, "HEALTHY measured", None),
            ("c03_cases_max", ["--out", fresh("c03"), "--seed", "7", "--cases", "900"], 0, "HEALTHY measured", None),
            ("c04_cases_max_p1", ["--out", fresh("c04"), "--seed", "7", "--cases", "903"], 2, None, "DENY OUT_OF_RANGE"),
            ("c05_cases_not_mult3", ["--out", fresh("c05"), "--seed", "7", "--cases", "31"], 2, None, "DENY NOT_MULT3"),
            ("c06_seed_min_m1", ["--out", fresh("c06"), "--seed", "0"], 2, None, "DENY OUT_OF_RANGE"),
            ("c07_seed_min", ["--out", fresh("c07"), "--seed", "1"], 0, "HEALTHY measured", None),
            ("c08_seed_max", ["--out", fresh("c08"), "--seed", "2147483647"], 0, "HEALTHY measured", None),
            ("c09_seed_max_p1", ["--out", fresh("c09"), "--seed", "2147483648"], 2, None, "DENY OUT_OF_RANGE"),
            ("c10_maxq_min_m1", ["--out", fresh("c10"), "--seed", "7", "--max-q", "0"], 2, None, "DENY OUT_OF_RANGE"),
            ("c11_maxq_min", ["--out", fresh("c11"), "--seed", "7", "--max-q", "1"], 0, "HEALTHY measured", None),
            ("c12_maxq_max", ["--out", fresh("c12"), "--seed", "7", "--max-q", "5"], 0, "HEALTHY measured", None),
            ("c13_maxq_max_p1", ["--out", fresh("c13"), "--seed", "7", "--max-q", "6"], 2, None, "DENY OUT_OF_RANGE"),
            # DENY invalid inputs
            ("d01_non_ascii", ["--out", fresh("d01"), "--seed", "7", "--oracle", "측정"], 2, None, "DENY NON_ASCII"),
            ("d02_unknown", ["--out", fresh("d02"), "--seed", "7", "--bogus", "1"], 2, None, "DENY UNKNOWN_FLAG"),
            ("d03_repeated", ["--out", fresh("d03"), "--seed", "7", "--seed", "8"], 2, None, "DENY REPEATED_FLAG"),
            ("d04_missing_val", ["--out", fresh("d04"), "--seed"], 2, None, "DENY MISSING_VALUE"),
            ("d05_bool_seed", ["--out", fresh("d05"), "--seed", "True"], 2, None, "DENY BAD_TYPE"),
            ("d06_nan_seed", ["--out", fresh("d06"), "--seed", "NaN"], 2, None, "DENY BAD_TYPE"),
            ("d07_inf_seed", ["--out", fresh("d07"), "--seed", "inf"], 2, None, "DENY BAD_TYPE"),
            ("d08_leading_zero", ["--out", fresh("d08"), "--seed", "07"], 2, None, "DENY LEADING_ZERO"),
            ("d09_bad_enum", ["--out", fresh("d09"), "--seed", "7", "--oracle", "other"], 2, None, "DENY BAD_ENUM"),
            ("d10_missing_seed", ["--out", fresh("d10")], 2, None, "DENY MISSING_REQUIRED"),
            ("d11_missing_out", ["--seed", "7"], 2, None, "DENY MISSING_REQUIRED"),
            # Precedence ties
            ("t01_unknown_vs_bool", ["--out", fresh("t01"), "--seed", "True", "--bogus", "1"], 2, None, "DENY UNKNOWN_FLAG"),
            ("t02_bad_int_vs_range", ["--out", fresh("t02"), "--seed", "abc", "--cases", "9999"], 2, None, "DENY BAD_INT"),
            # Oracle unmeasured exit 1
            ("v01_unmeasured", ["--out", fresh("v01"), "--seed", "7", "--oracle", "unmeasured"], 1, "HOLD oracle_unmeasured", None),
        ]
        for name, args, rc, out_p, err_p in cases:
            all_ok = expect(name, args, rc, out_p, err_p) and all_ok

        # --out safety refusals
        tool_dir = os.path.dirname(SCRIPT)
        non_empty = fresh("non_empty")
        os.makedirs(non_empty)
        with open(os.path.join(non_empty, "x.txt"), "w", encoding="utf-8") as fh:
            fh.write("x")
        file_target = fresh("file_target")
        with open(file_target, "w", encoding="utf-8") as fh:
            fh.write("x")
        sym_target = fresh("sym_target")
        os.symlink(fresh("sym_real"), sym_target)

        # Symlink parent with missing child (refuses symlink anywhere in path)
        real_parent = fresh("real_parent")
        os.makedirs(real_parent)
        sym_parent = fresh("sym_parent")
        os.symlink(real_parent, sym_parent)
        missing_child_under_sym = os.path.join(sym_parent, "missing_child")

        # Existing empty folder (accepted per documented policy)
        existing_empty = fresh("existing_empty")
        os.makedirs(existing_empty)

        out_cases = [
            ("o01_tool_dir", ["--out", tool_dir, "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o02_descendant", ["--out", os.path.join(tool_dir, "sub_out"), "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o03_ancestor", ["--out", os.path.dirname(tool_dir), "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o04_non_empty", ["--out", non_empty, "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o05_existing_file", ["--out", file_target, "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o06_symlink", ["--out", sym_target, "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o07_symlink_parent", ["--out", missing_child_under_sym, "--seed", "7"], 2, None, "DENY BAD_OUT_PATH"),
            ("o08_existing_empty", ["--out", existing_empty, "--seed", "7"], 0, "HEALTHY measured", None),
        ]
        for name, args, rc, out_p, err_p in out_cases:
            all_ok = expect(name, args, rc, out_p, err_p) and all_ok

        # Confirm missing_child_under_sym was NOT created
        if os.path.exists(os.path.join(real_parent, "missing_child")):
            print("[FAIL] o07_symlink_parent created child under symlinked parent")
            all_ok = False

        # Deterministic rerun check
        r1 = fresh("det1")
        r2 = fresh("det2")
        rc1, _, _ = run_cli(["--out", r1, "--seed", "42"])
        rc2, _, _ = run_cli(["--out", r2, "--seed", "42"])
        with open(os.path.join(r1, "result.txt"), "rb") as fh:
            b1 = fh.read()
        with open(os.path.join(r2, "result.txt"), "rb") as fh:
            b2 = fh.read()
        det_ok = rc1 == 0 and rc2 == 0 and b1 == b2
        print(f"[{'OK' if det_ok else 'FAIL'}] det_rerun: bytes={len(b1)} equal={b1 == b2}")
        all_ok = all_ok and det_ok

        total = len(cases) + len(out_cases) + 1
        print(f"SUMMARY: total={total} all_ok={all_ok}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
