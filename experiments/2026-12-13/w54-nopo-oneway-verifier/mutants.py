"""w54 mutation runner: each mutant edits nopo_gate.py once and must be killed by an assertion.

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

MUTANTS = [
    # 16 mutants from the PACK
    ("m01_nopo_uses_promote", 'if rule == "promote":\n        w = [p * (1 + eta',
     'if rule in ("promote", "nopo"):\n        w = [p * (1 + eta'),
    ("m02_gamma0_c0_weight_zero", "if gamma == 0:\n        return Fraction(1)",
     "if gamma == 0:\n        return Fraction(1) if s > 0 else Fraction(0)"),
    ("m03_support_trials_g", "n = trials\n", "n = trials + 1\n"),
    ("m04_tie_highest_index", "(-(exact[i] * ONE - fl[i]), i)", "(-(exact[i] * ONE - fl[i]), -i)"),
    ("m05_leftover_dropped", "for i in order[:left]:", "for i in order[:0]:"),
    ("m06_float_grid", "fl = [(x.numerator * ONE) // x.denominator for x in exact]",
     "fl = [int(float(x) * ONE) for x in exact]"),
    ("m07_int_rationals", "    if not RAT_RE.fullmatch(t):\n        raise Deny(\"bad_rational\")",
     "    try:\n        int(t.partition(\"/\")[0])\n        int(t.partition(\"/\")[2] or \"1\")\n"
     "    except ValueError:\n        raise Deny(\"bad_rational\")"),
    ("m08_bool_as_int", "def _is_int(x):\n    return type(x) is int", "def _is_int(x):\n    return isinstance(x, int)"),
    ("m09_bom_stripped", "if data[:3] == BOM:\n        raise Deny(\"bom_rejected\")",
     "if data[:3] == BOM:\n        data = data[3:]"),
    ("m10_depth_counts_strings", "elif ch == '\"':\n            in_str = True", "elif ch == '\"':\n            in_str = False"),
    ("m11_duplicate_last_wins", "if k in seen:", "if k in seen and not seen:"),
    ("m12_gate_nopo_promotes_unconfirmed", '"promote_unconfirmed" if rule == "promote" else "hold"',
     '"promote_unconfirmed"'),
    ("m13_c0_batch_still_retires", 'if rule == "nopo" and support == 0:', 'if rule == "nopo" and support < 0:'),
    ("m14_bit_check_removed", 'raise Deny("bit_budget_exceeded")', "continue"),
    ("m15_deny_order_bom_first",
     "    if len(data) > MAX_BYTES:\n        raise Deny(\"input_too_large\")\n"
     "    if data[:3] == BOM:\n        raise Deny(\"bom_rejected\")\n",
     "    if data[:3] == BOM:\n        raise Deny(\"bom_rejected\")\n"
     "    if len(data) > MAX_BYTES:\n        raise Deny(\"input_too_large\")\n"),
    ("m16_rule_reads_kind", "fal = [c[2] for c in cards]",
     "fal = [0 if c[1] == \"genuine\" else c[2] for c in cards]"),
    # 8 mutants from DONE-WHEN F7
    ("m17_budget_ge", "if Fraction(sh, ONE) > cfg[\"budget\"]:", "if Fraction(sh, ONE) >= cfg[\"budget\"]:"),
    ("m18_fig3_gamma0", "if gamma == 0:\n        return Fraction(1)",
     "if gamma == 0:\n        return 1 - (1 - s) ** trials"),
    ("m19_caller_bin_g", "support_weight(group - 1, s, group, gamma)", "support_weight(group, s, group, gamma)"),
    ("m20_budget_4096", "BIT_BUDGET = 8192", "BIT_BUDGET = 4096"),
    ("m21_unmeasured_not_support", "for _, checks, refuted, _ in cards if refuted == 0)",
     "for _, checks, refuted, _ in cards if refuted == 0 and checks > 0)"),
    ("m22_nan_after_duplicates",
     "doc = json.loads(text, parse_constant=_non_finite, object_pairs_hook=_pairs)",
     "json.loads(text, object_pairs_hook=_pairs)\n        doc = json.loads(text, parse_constant=_non_finite)"),
    ("m23_only_jsondecodeerror", "    except ValueError:\n        raise Deny(\"bad_json\")",
     "    except json.JSONDecodeError:\n        raise Deny(\"bad_json\")"),
    ("m24_unclosed_string_rescan", "            depth -= 1\n    return deepest",
     "            depth -= 1\n    if in_str:\n        return max(deepest, depth_scan(text[text.rfind('\"') + 1:]))\n"
     "    return deepest"),
]
CONTROL = ("control_unmutated", None, None)
ABSENT = ("probe_absent_anchor", "THIS ANCHOR DOES NOT EXIST", "x")


def run_one(src, name, old, new):
    if old is not None:
        if src.count(old) != 1:
            return "RUNNER_ERROR"
        src = src.replace(old, new)
    with tempfile.TemporaryDirectory() as td:
        for f in ("test_nopo_gate.py", "oracle.py", "README.md"):
            shutil.copy(os.path.join(HERE, f), td)
        shutil.copytree(os.path.join(HERE, "fixtures"), os.path.join(td, "fixtures"))
        with open(os.path.join(td, "nopo_gate.py"), "w", encoding="utf-8") as fh:
            fh.write(src)
        p = subprocess.run([sys.executable, "-B", "test_nopo_gate.py", "--failfast"], cwd=td,
                           capture_output=True, text=True,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    last = (p.stdout.strip().splitlines() or [""])[-1]
    if last.startswith("summary ") and "failures=0" not in last.split():
        return "KILLED"
    if p.returncode == 0 and "failures=0 errors=0" in last:
        return "SURVIVED"
    return "RUNNER_ERROR"


def main():
    with open(os.path.join(HERE, "nopo_gate.py"), encoding="utf-8") as fh:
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
