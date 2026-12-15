"""w55 mutation runner: each mutant edits targeted_review.py once and must be killed by an assertion.

A mutant whose anchor text is absent (or appears more than once) reports RUNNER_ERROR.
The unmutated control must survive.
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.path.basename(HERE)

MUTANTS = [
    # 20 design mutants
    ("m01_swap_l1_l0_in_factor", "return chk(g * l1 + (1 - g) * l0)", "return chk(g * l0 + (1 - g) * l1)"),
    ("m02_no_normalization", "return [chk(x / z) for x in w]", "return [chk(x) for x in w]"),
    ("m03_escalate_gate_strict", 'if hi >= 1 - m["alpha"]:', 'if hi > 1 - m["alpha"]:'),
    ("m04_tau_inclusive", 'sum(p for p, g in zip(post, m["grid"]) if g > m["thr"])', 'sum(p for p, g in zip(post, m["grid"]) if g >= m["thr"])'),
    ("m05_tie_highest_index", "best = max(cand, key=lambda i: (keys[i], -i))", "best = max(cand, key=lambda i: (keys[i], i))"),
    ("m06_ring_cap_off_by_one", 'used_by_ring.get(it["ring"], 0) < m["ring_cap"]', 'used_by_ring.get(it["ring"], 0) <= m["ring_cap"]'),
    ("m07_budget_cap_6", '"budget": (1, 5)', '"budget": (1, 6)'),
    ("m08_bool_as_int", "def _is_int(x):\n    return type(x) is int", "def _is_int(x):\n    return isinstance(x, int)"),
    ("m09_int_as_stop_bool", "if type(v) is not bool:", "if type(v) not in (bool, int):"),
    ("m10_bare_int_rationals", "    if not RAT_RE.fullmatch(s):\n        raise Deny(\"bad_rational\", where)\n    return F(s)",
     "    try:\n        a, _, b = s.partition(\"/\")\n        return F(int(a), int(b or \"1\"))\n"
     "    except (ValueError, ZeroDivisionError):\n        raise Deny(\"bad_rational\", where)"),
    ("m11_bom_after_decode",
     "    if data.startswith(b\"\\xef\\xbb\\xbf\"):\n        raise Deny(\"bom_rejected\")\n    try:\n        text = data.decode(\"utf-8\", errors=\"strict\")\n    except UnicodeDecodeError:\n        raise Deny(\"bad_utf8\")\n",
     "    try:\n        text = data.decode(\"utf-8\", errors=\"strict\")\n    except UnicodeDecodeError:\n        raise Deny(\"bad_utf8\")\n    if text.startswith(\"\\ufeff\"):\n        raise Deny(\"bom_rejected\")\n"),
    ("m12_no_pairs_hook", "object_pairs_hook=_pairs, ", ""),
    ("m13_no_parse_constant", "parse_constant=_const, ", ""),
    ("m14_depth_counts_strings", "        elif ch == '\"':\n            ins = True\n", "        elif ch == '\"':\n            ins = False\n"),
    ("m15_bit_check_removed", "    if b > BIT_BUDGET:\n        raise Deny(\"bit_budget_exceeded\")\n", ""),
    ("m16_grid_lcm_cap_removed", "if math.lcm(", "if False and math.lcm("),
    ("m17_target_on_theta", 'phi = [1 if g > m["thr"] else 0 for g in m["grid"]]', 'phi = list(m["grid"])'),
    ("m18_no_policies_disagree", 'return "ESCALATE", "policies_disagree"', "return e[0], e[1]"),
    ("m19_healthy_for_hold", 'return "HOLD", "undecided", hi', 'return "HEALTHY", "undecided", hi'),
    ("m20_float_in_gate", 'if hi >= 1 - m["alpha"]:', 'if float(hi) >= 1 - float(m["alpha"]):'),
    # 6 mutants from the review fixes
    ("m21_grid_interior_rule_off", "if not any(0 < g < 1 for g in grid):", "if not grid:"),
    ("m22_stderr_echo_on", "(d.code, DETAIL[d.code])", "(d.code, d.where or DETAIL[d.code])"),
    ("m23_s_isreg_off", "if not stat.S_ISREG(st.st_mode):", "if stat.S_ISREG(st.st_mode) and False:"),
    ("m24_ratio_check_not_strict", ">= bins[i + 1][1] * bins[i][2]", "> bins[i + 1][1] * bins[i][2]"),
    ("m25_lcg_first_draw_is_seed", "        x = (1103515245 * x + 12345) % (2**31)\n        keys.append(x)\n",
     "        keys.append(x)\n        x = (1103515245 * x + 12345) % (2**31)\n"),
    ("m26_healthy_gate_strict", 'if hi <= m["alpha"]:', 'if hi < m["alpha"]:'),
]
CONTROL = ("control_unmutated", None, None)
ABSENT = ("probe_absent_anchor", "THIS ANCHOR DOES NOT EXIST", "x")


def run_one(src, name, old, new):
    if old is not None:
        if src.count(old) != 1:
            return "RUNNER_ERROR"
        src = src.replace(old, new)
    with tempfile.TemporaryDirectory() as td:
        dst = os.path.join(td, NAME)
        shutil.copytree(HERE, dst)
        day = os.path.join(os.path.dirname(HERE), "README.md")
        if os.path.exists(day):
            shutil.copy(day, td)
        with open(os.path.join(dst, "targeted_review.py"), "w", encoding="utf-8") as fh:
            fh.write(src)
        try:
            p = subprocess.run([sys.executable, "-B", "test_targeted_review.py", "--failfast"], cwd=dst,
                               capture_output=True, text=True, timeout=600,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired:
            return "RUNNER_ERROR"
    last = (p.stdout.strip().splitlines() or [""])[-1]
    if last.startswith("summary ") and "failures=0 errors=0" not in last:
        return "KILLED"
    if p.returncode == 0 and last.endswith("failures=0 errors=0"):
        return "SURVIVED"
    return "RUNNER_ERROR"


def main():
    with open(os.path.join(HERE, "targeted_review.py"), encoding="utf-8") as fh:
        src = fh.read()
    ok = True
    killed = 0
    for name, old, new in MUTANTS:
        r = run_one(src, name, old, new)
        killed += r == "KILLED"
        ok &= r == "KILLED"
        print("%s %s" % (r, name))
    c = run_one(src, *CONTROL)
    a = run_one(src, *ABSENT)
    print("%s %s" % (c, CONTROL[0]))
    print("%s %s" % (a, ABSENT[0]))
    ok &= c == "SURVIVED" and a == "RUNNER_ERROR"
    print("mutants killed=%d/%d control=%s absent_anchor=%s" % (killed, len(MUTANTS), c, a))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
