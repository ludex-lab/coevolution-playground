"""Deterministic test report for run_tests.sh (no timings, no paths)."""
import io
import sys
import unittest

import test_oracle
import test_tds
import tds


def main():
    stream = io.StringIO()
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for mod in (test_tds, test_oracle):
        suite.addTests(loader.loadTestsFromModule(mod))
    res = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    ok = res.wasSuccessful()
    print("unittest: %d tests, %d failures, %d errors, %d skipped -> %s"
          % (res.testsRun, len(res.failures), len(res.errors), len(res.skipped), "OK" if ok else "FAILED"))
    if not ok:
        print(stream.getvalue())
    cases = test_tds.CASES
    groups = {}
    for c in cases:
        g = c["name"].split("/")[0]
        groups[g] = groups.get(g, 0) + 1
    print("golden cases: %d (%s), mismatches %d" % (len(cases), ", ".join("%s %d" % kv for kv in sorted(groups.items())),
                                                    len(test_tds.run_cases(tds))))
    deny = sorted(c["name"][5:] for c in cases if c["name"].startswith("deny/"))
    print("DENY closed set: %d codes, %d one-to-one deny/ fixtures observed" % (len(tds.DENY_CODES), len(deny)))
    print("O1 snr closed form vs enumeration: %d cases, %d disagreements"
          % (len(test_oracle.o1_cases()), test_oracle.o1_disagreements(tds, test_oracle.o1_cases())))
    c = test_oracle.o2_census()
    print("O2 selector vs pairwise oracle: %d tensors (equal-class ties %d, unequal suite sizes %d, all identical %d), %d disagreements"
          % (len(test_oracle.o2_cases()), c["equal_class_ties"], c["unequal_suite_sizes"], c["all_identical"],
             test_oracle.o2_disagreements(tds, test_oracle.o2_cases())))
    print("O3 empirical SNR ratio (toy i.i.d. model, 4000 seeded replicates per cell):")
    for mu, m, emp, exact in test_oracle.o3_table():
        e = "undefined" if emp is None else "%.3f" % float(emp)
        print("  mu=%s m=%d empirical=%s exact=%s m^2=%d" % (mu, m, e, exact, m * m))
    print("O4 collision expectation E[delta_hat] == 1 - sum q^2: %d failures" % test_oracle.o4_failures())
    files = test_tds.tree_files()
    print("banned-stem hits (hashed scan, %d files incl. day README): %d" % (len(files), sum(
        test_tds.stem_hits(test_tds._rd(p, mode="rb").decode("latin-1")) for p in files)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
