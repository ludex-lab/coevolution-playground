#!/usr/bin/env python3
"""Targeted mutant gauntlet (>=12 mutants) for w66-counterfactual-trace-audit."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def refresh_sums(exp_dir):
    files = sorted(
        fn for fn in os.listdir(exp_dir)
        if os.path.isfile(os.path.join(exp_dir, fn)) and fn != "SHA256SUMS"
    )
    lines = [f"{sha256_file(os.path.join(exp_dir, fn))}  {fn}" for fn in files]
    with open(os.path.join(exp_dir, "SHA256SUMS"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def replace_once(path, old, new):
    text = open(path, "r", encoding="utf-8").read()
    if old not in text:
        raise RuntimeError(f"mutant anchor not found in {path}: {old!r}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace(old, new, 1))


def run_suite(exp_dir, include_commit_check=False):
    cmds = [
        [sys.executable, "-I", "-B", os.path.join(exp_dir, "test_trace_audit.py")],
        [sys.executable, "-I", "-B", os.path.join(exp_dir, "check_fixtures.py")],
    ]
    if include_commit_check:
        cmds.append([sys.executable, "-I", "-B", os.path.join(exp_dir, "commit_order_check.py")])
    for cmd in cmds:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            return False, os.path.basename(cmd[-1])
    return True, "survived"


def build_mutants():
    def m01(d):
        replace_once(os.path.join(d, "trace_audit.py"), "MIN_SEED = 1", "MIN_SEED = 0")

    def m02(d):
        replace_once(os.path.join(d, "trace_audit.py"), "MAX_CASES = 900", "MAX_CASES = 903")

    def m03(d):
        replace_once(os.path.join(d, "trace_audit.py"), "if cases % 3 != 0:", "if False:")

    def m04(d):
        replace_once(os.path.join(d, "trace_audit.py"), "MAX_MAX_Q = 5", "MAX_MAX_Q = 6")

    def m05(d):
        replace_once(
            os.path.join(d, "trace_audit.py"),
            'if tok not in known_val and tok not in known_bool:\n            deny("UNKNOWN_FLAG", f"unrecognized token {tok!r}")',
            'if tok not in known_val and tok not in known_bool:\n            i += 1\n            continue',
        )

    def m06(d):
        replace_once(
            os.path.join(d, "trace_audit.py"),
            'if out_abs.startswith(tdir + os.sep):\n            deny("BAD_OUT_PATH", "--out cannot be inside tool folder")',
            'if False:\n            deny("BAD_OUT_PATH", "--out cannot be inside tool folder")',
        )

    def m07(d):
        # Revert symlink-parent guard: only check os.path.islink(raw_path), missing symlinked parent
        replace_once(
            os.path.join(d, "trace_audit.py"),
            "if has_symlink_in_path(out_raw):",
            "if os.path.islink(out_raw):",
        )

    def m08(d):
        # Queried-tool flip bug in audit_cf_1flip
        replace_once(
            os.path.join(d, "trace_audit.py"),
            "if t in queried_set:\n            continue",
            "if False:\n            continue",
        )

    def m09(d):
        # 1-flip truncation in audit_cf_exact
        replace_once(
            os.path.join(d, "trace_audit.py"),
            "for dist in range(1, len(unqueried) + 1):",
            "for dist in range(1, min(1, len(unqueried)) + 1):",
        )

    def m10(d):
        # S1 witness drop: emit queried tool 0 as witness
        replace_once(
            os.path.join(d, "trace_audit.py"),
            "return True, unqueried[idx[0]], cf_t, dist",
            "return True, 0, cf_t, dist",
        )

    def m11(d):
        # blind_null budget break
        replace_once(
            os.path.join(d, "trace_audit.py"),
            "blind_set = set(blind_idx[:k_1flip])",
            "blind_set = set(blind_idx[:k_1flip // 2])",
        )

    def m12(d):
        # Exit-code break on unmeasured oracle
        replace_once(
            os.path.join(d, "trace_audit.py"),
            'sys.stdout.write("HOLD oracle_unmeasured\\n")\n        sys.exit(1)',
            'sys.stdout.write("HOLD oracle_unmeasured\\n")\n        sys.exit(0)',
        )

    def m13(d):
        # Tamper committed results_main.out AND refresh SHA256SUMS
        p = os.path.join(d, "results_main.out")
        txt = open(p, "r", encoding="utf-8").read()
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(txt.replace("status=FAILED", "status=HELD", 1) if "status=FAILED" in txt else txt + "#tamper\n")
        refresh_sums(d)

    def m14(d):
        # Delete day README.md
        os.remove(os.path.join(os.path.dirname(d), "README.md"))

    return [
        ("m01_cap_seed_min", m01, False),
        ("m02_cap_cases_max", m02, False),
        ("m03_cap_cases_mult3", m03, False),
        ("m04_cap_maxq_max", m04, False),
        ("m05_prec_unknown_flag", m05, False),
        ("m06_out_refuse_descendant", m06, False),
        ("m07_out_refuse_symlink_parent", m07, False),
        ("m08_queried_tool_flip_bug", m08, False),
        ("m09_cf_exact_1flip_trunc", m09, False),
        ("m10_s1_witness_drop", m10, False),
        ("m11_blind_null_budget_break", m11, False),
        ("m12_exit_code_unmeasured", m12, False),
        ("m13_tamper_result_refreshed_sums", m13, True),
        ("m14_tamper_delete_day_readme", m14, True),
    ]


def main():
    has_commit2 = os.path.isfile(os.path.join(HERE, "results_main.out"))
    mutants = build_mutants()
    killed = 0
    total = 0
    for name, fn, needs_c2 in mutants:
        if needs_c2 and not has_commit2:
            continue
        total += 1
        scratch = tempfile.mkdtemp(prefix="w66_mut_")
        try:
            day_dir = os.path.join(scratch, "2026-12-27")
            os.makedirs(day_dir)
            src_day_readme = os.path.join(os.path.dirname(HERE), "README.md")
            if os.path.isfile(src_day_readme):
                shutil.copy2(src_day_readme, os.path.join(day_dir, "README.md"))
            exp_copy = os.path.join(day_dir, os.path.basename(HERE))
            shutil.copytree(HERE, exp_copy)
            fn(exp_copy)
            survived, killer = run_suite(exp_copy, include_commit_check=needs_c2)
            if not survived:
                killed += 1
                print(f"[KILLED] {name} (by {killer})")
            else:
                print(f"[SURVIVED] {name}")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    print(f"MUTANT_SUMMARY: killed={killed}/{total}")
    sys.exit(0 if killed == total and total >= 12 else 1)


if __name__ == "__main__":
    main()
