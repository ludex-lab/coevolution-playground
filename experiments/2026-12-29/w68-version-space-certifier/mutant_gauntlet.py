#!/usr/bin/env python3
"""Mutant gauntlet: 12 source mutations, each in a temporary copy, each must be killed
by an assertion failure in the tests. A crash, error, or syntax failure is not a kill.
The unmutated copy must succeed first. No mutation runs regime out scoring."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

MUTANTS = [
    ("01 disagreement returns CERTIFIED", "vs_certifier.py",
     '    return "HOLD", None, len(vs)\n',
     '    return "CERTIFIED", run_prog(vs[0], target), len(vs)\n'),
    ("02 empty version space returns CERTIFIED", "vs_certifier.py",
     '        return "HOLD", None, 0\n',
     '        return "CERTIFIED", 0, 0\n'),
    ("03 oracle reads the true rule", "vs_certifier.py",
     "    vs = version_space(demos)\n    if not vs:\n",
     "    vs = version_space(demos)\n    hidden = sys._getframe(1).f_locals.get('rule')\n    if hidden is not None and vs:\n        return \"CERTIFIED\", truth(hidden, target), len(vs)\n    if not vs:\n"),
    ("04 oracle reads the regime", "vs_certifier.py",
     "    vs = version_space(demos)\n    if not vs:\n",
     "    vs = version_space(demos)\n    if sys._getframe(1).f_locals.get('regime') == 'out':\n        return \"HOLD\", None, len(vs)\n    if not vs:\n"),
    ("05 version space retains contradicting programs", "vs_certifier.py",
     "return [p for p in G if all(run_prog(p, x) == y for x, y in demos)]",
     "return [p for p in G if any(run_prog(p, x) == y for x, y in demos) or not demos]"),
    ("06 forced-null error pooled with certified targets", "vs_certifier.py",
     "null_wrong = ratio(g[\"split_exp_wrong\"], g[\"split\"])",
     "null_wrong = ratio(g[\"split_exp_wrong\"] + g[\"cert_wrong\"], g[\"split\"] + g[\"cert\"])"),
    ("07 target set includes demonstration contexts", "vs_certifier.py",
     "            if target in demos_x:\n                continue\n",
     "            if target in demos_x and k < 0:\n                continue\n"),
    ("08 out draws in-grammar rules", "vs_certifier.py",
     "        return rule_out(rng)\n",
     "        return rule_in(rng)\n"),
    ("09 H2 divides errors by all targets", "vs_certifier.py",
     "h2 = None if (null_wrong is None or cert_wrong is None) else null_wrong - cert_wrong",
     "h2 = None if (null_wrong is None or cert_wrong is None) else ratio(g[\"split_exp_wrong\"], g[\"targets\"]) - ratio(g[\"cert_wrong\"], g[\"targets\"])"),
    ("10 wrong count compares against the inverted label", "vs_certifier.py",
     "wrong = int(pred != y)",
     "wrong = int(pred == y)"),
    ("11 input cap loosened", "vs_certifier.py",
     "TASKS_MIN, TASKS_MAX = 30, 900",
     "TASKS_MIN, TASKS_MAX = 30, 9000"),
    ("12 rerun comparison skipped", "commit_order_check.py",
     "    if got_json != want_json:\n",
     "    if False and got_json != want_json:\n"),
]

# Mutant 12 also skips the demo.out comparison; main() adds that second edit.


def run_tests(folder):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest"], cwd=folder,
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stderr + p.stdout


def main():
    killed = []
    survived = []
    not_kill = []
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "base")
        shutil.copytree(HERE, base, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        code, out = run_tests(base)
        if code != 0:
            print("unmutated copy failed")
            print(out[-2000:])
            return 1
        print("unmutated copy: OK")
        for name, fname, old, new in MUTANTS:
            mdir = os.path.join(td, name[:2])
            shutil.copytree(base, mdir)
            path = os.path.join(mdir, fname)
            src = open(path, encoding="utf-8").read()
            if src.count(old) != 1:
                print(name, "mutation site count", src.count(old))
                not_kill.append(name)
                continue
            open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
            if name.startswith("12"):
                src2 = open(path, encoding="utf-8").read()
                old2 = "    if got_demo != want_demo:\n"
                if src2.count(old2) == 1:
                    open(path, "w", encoding="utf-8").write(src2.replace(old2, "    if False and got_demo != want_demo:\n", 1))
            code, out = run_tests(mdir)
            failed = "\nFAIL:" in "\n" + out or out.startswith("FAIL:")
            errored = "\nERROR:" in "\n" + out or out.startswith("ERROR:")
            if code != 0 and failed and not errored:
                killed.append(name)
                print("killed:", name)
            elif code != 0:
                not_kill.append(name)
                print("not an assertion kill:", name)
                print(out[-1500:])
            else:
                survived.append(name)
                print("survived:", name)
    print(f"killed {len(killed)}/12")
    if survived or not_kill:
        print("survivors:", survived, "non-assertion:", not_kill)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
