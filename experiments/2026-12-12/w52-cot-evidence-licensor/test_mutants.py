"""Self-checks of the mutation runner (the suite itself runs from run_all.py)."""

import os
import unittest

import mutants

HERE = os.path.dirname(os.path.abspath(__file__))


class Runner(unittest.TestCase):
    def test_probe_removed_gives_runner_error(self):
        with open(os.path.join(HERE, "licensor.py"), encoding="utf-8") as handle:
            source = handle.read()
        self.assertEqual(mutants.run_one(source, probe="probe_that_is_not_here.py"), "RUNNER_ERROR")

    def test_unmatched_mutant_gives_runner_error(self):
        self.assertIsNone(mutants.mutate("abc", "zzz", "y"))
        self.assertEqual(mutants.run_one(None), "RUNNER_ERROR")

    def test_every_mutant_matches_exactly_once(self):
        with open(os.path.join(HERE, "licensor.py"), encoding="utf-8") as handle:
            source = handle.read()
        self.assertGreaterEqual(len(mutants.MUTANTS), 14)
        for name, old, new in mutants.MUTANTS:
            with self.subTest(name=name):
                self.assertEqual(source.count(old), 1)
                self.assertNotEqual(old, new)

    def test_names_unique(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
