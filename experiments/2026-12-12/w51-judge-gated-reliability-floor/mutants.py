#!/usr/bin/env python3
"""Mutation suite for the w51 gate. Each mutant edits one exact source span in a copy of
this folder and runs the fast test modules. A mutant counts as killed only when the probe
line shows the mutated module was imported AND unittest ran and failed. Crashes, timeouts
and a missing probe never count as kills.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
FAST = ["test_cli", "test_hardening", "test_oracle", "test_model"]
G = "reliability_floor.py"
O = "oracle.py"
MUTANTS = [
    ("M01_class_floor_lt_vs_le", G, "if 0 < v and v < mpc]", "if 0 < v and v <= mpc]"),
    ("M02_floor_on_point_estimate", G, "clears = ge_root(J - floor, Z2 * vJ)", "clears = J >= floor"),
    ("M03_bool_accepted_as_int", G, "return type(v) is int", "return isinstance(v, int)"),
    ("M04_float_parsed_tolerance", G, "    return Fraction(text)\n", "    return Fraction(float(text))\n"),
    ("M05_wald_not_agresti_coull", G, "    nt = n + Z2\n    pt = (x + Z2 / 2) / nt\n", "    nt = Fraction(n)\n    pt = x / nt\n"),
    ("M06_classic_ppi_not_tuned", G, "theta = ybar + lam * (r - fbar)", "theta = ybar + (r - fbar)"),
    ("M07_gold_design_ignored", G, 'random_design = c["design"] == "random_subsample"', "random_design = True"),
    ("M08_k_mismatch_extrapolated", G, 'k_ok = c["K_cal"] == c["K"]', "k_ok = True"),
    ("M09_clipping_removed", G, "rg_clipped = raw < 0 or raw > 1", "rg_clipped = False"),
    ("M10_empty_class_n_zero_unguarded", G, "empty = n1 == 0 or n0 == 0", "empty = False"),
    ("M11_deep_nesting_uncaught", G, '    except (RecursionError, OverflowError, MemoryError):\n        raise Deny("bad_json", "nesting or size too deep to parse")\n', ""),
    ("M12_duplicate_keys_accepted", G, "        if k in obj:\n", "        if False:\n"),
    ("M13_escape_removed", G, "        elif ch.isprintable():\n", "        elif True:\n"),
    ("M14_byte_cap_ge", G, "if len(data) > CAP:", "if len(data) >= CAP:"),
    ("M15_efficiency_check_removed", G, "if v_rg < v_gold:", "if True:"),
    ("M16_point_slip_precision", G, "if ge_root(tol - ad, Z2 * v):", "if ad <= tol:"),
    ("M17_inverted_on_point_estimate", G, "if gt_root(-J, Z2 * vJ):", "if True:"),
    ("M18_deny_exit_one", G, '        return 2, "", "DENY %s: %s\\n" % (d.code, d.detail)\n    return run_obj(obj)', '        return 1, "", "DENY %s: %s\\n" % (d.code, d.detail)\n    return run_obj(obj)'),
    ("M19_j_zero_divided_as_floor", G, "        if J == 0:\n", "        if False:\n"),
    ("M20_verdict_not_by_severity", G, "F.sort(key=lambda f: (SEV_RANK[f[0]], f[1]))", "F.sort(key=lambda f: f[1])"),
]
SELF = [
    ("S1_break_oracle_alone", O, 'ok_floor = atleast(jj - case["j_floor"], vj)', 'ok_floor = jj >= case["j_floor"]', ["test_oracle"], True, "DETECTED"),
    ("S2_break_gate_alone", G, "clears = ge_root(J - floor, Z2 * vJ)", "clears = J >= floor", ["test_oracle"], True, "DETECTED"),
    ("S3_probe_removed", G, "clears = ge_root(J - floor, Z2 * vJ)", "clears = J >= floor", FAST, False, "RUNNER_ERROR"),
]


def run_one(name, target, old, new, modules, probe=True):
    work = tempfile.mkdtemp()
    try:
        dst = os.path.join(work, "w")
        shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        path = os.path.join(dst, target)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        if src.count(old) != 1:
            return "RUNNER_ERROR"
        src = src.replace(old, new)
        mark = os.path.join(work, "probe.txt")
        if probe:
            src += "\nimport os as _o\nopen(_o.environ['W51_PROBE_FILE'], 'a').write('PROBE_LOADED %s\\n')\n" % name
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(src)
        env = dict(os.environ, W51_PROBE_FILE=mark, PYTHONDONTWRITEBYTECODE="1")
        try:
            p = subprocess.run([sys.executable, "-B", "-m", "unittest"] + modules, cwd=dst, env=env,
                               capture_output=True, text=True, timeout=240)
        except subprocess.TimeoutExpired:
            return "TIMEOUT"
        loaded = os.path.exists(mark) and ("PROBE_LOADED %s" % name) in open(mark, encoding="utf-8").read()
        ran = re.search(r"^Ran \d+ tests?", p.stderr, re.M)
        if not loaded:
            return "RUNNER_ERROR"
        if not ran:
            return "CRASH"
        return "SURVIVED" if p.returncode == 0 else "KILLED"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    jobs = [("control", G, "\nCAP = 65536\n", "\nCAP = 65536\n", FAST, True)]
    jobs += [(n, t, o, w, FAST, True) for n, t, o, w in MUTANTS]
    jobs += [(n, t, o, w, m, p) for n, t, o, w, m, p, _ in SELF]
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(lambda j: run_one(*j), jobs))
    out = {}
    for j, v in zip(jobs, res):
        out[j[0]] = v
    ok = out["control"] == "SURVIVED"
    print("%-12s %s" % (out["control"], "control (unmutated)"))
    killed = 0
    for n, *_ in MUTANTS:
        print("%-12s %s" % (out[n], n))
        killed += out[n] == "KILLED"
    ok = ok and killed == len(MUTANTS)
    for n, t, o, w, m, p, want in SELF:
        got = "DETECTED" if out[n] == "KILLED" else out[n]
        print("%-12s %s (want %s)" % (got, n, want))
        ok = ok and got == want
    bad = sum(1 for n, *_ in MUTANTS if out[n] in ("CRASH", "TIMEOUT", "RUNNER_ERROR"))
    print("mutants killed=%d/%d control=%s crash_timeout_runner_error=%d self_checks=%s"
          % (killed, len(MUTANTS), out["control"], bad, "OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
