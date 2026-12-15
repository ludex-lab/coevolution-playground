"""Deterministic test runner used by run_tests.sh (no timings in its output)."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

MODULES = ["test_licensor", "test_hardening", "test_oracle", "test_mutants", "test_hygiene", "test_demo"]


def main():
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for name in MODULES:
        suite.addTests(loader.loadTestsFromName(name))
    ids = []

    def walk(s):
        for t in s:
            if isinstance(t, unittest.TestSuite):
                walk(t)
            else:
                ids.append(t.id())
    walk(suite)
    result = unittest.TestResult()
    suite.run(result)
    bad = dict((t.id(), "error") for t, _ in result.errors)
    bad.update((t.id(), "failure") for t, _ in result.failures)
    lines = ["# unittest"]
    for tid in ids:
        lines.append("%-8s %s" % (bad.get(tid, "ok"), tid))
    lines.append("tests %d, failures %d, errors %d, skipped %d" % (
        result.testsRun, len(result.failures), len(result.errors), len(result.skipped)))
    for t, tb in result.errors + result.failures:
        lines.append(tb)

    import corpus
    import licensor
    import oracle
    rep = corpus.compare(corpus.build(), licensor.check_bytes, oracle.judge)
    lines.append("# seeded corpus (random.Random(5252))")
    lines.append("statements %d, oracle disagreements %d, deny %d" % (rep["n"], rep["disagreements"], rep["denies"]))
    lines.append("verdicts " + ", ".join("%s %d" % (k, rep["verdicts"][k]) for k in ("HEALTHY", "HOLD", "ESCALATE")))
    for code in licensor.FINDING_CODES:
        lines.append("sole %-28s %d" % (code, rep["sole"][code]))
    lines.append("min sole count %d" % min(rep["sole"][c] for c in licensor.FINDING_CODES))
    sys.stdout.write("\n".join(lines) + "\n# mutation suite\n")
    sys.stdout.flush()

    import mutants
    mut_code = mutants.main()
    green = result.wasSuccessful() and not result.skipped and mut_code == 0
    sys.stdout.write("# result: %s\n" % ("green" if green else "red"))
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
