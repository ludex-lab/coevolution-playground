"""Oracle tests: seeded corpus agreement, sole-finding coverage and self-checks."""

import unittest

import corpus
import licensor as L
import oracle as O

STATEMENTS = corpus.build()
REPORT = corpus.compare(STATEMENTS, L.check_bytes, O.judge)


class SeededCorpus(unittest.TestCase):
    def test_size_at_least_2000(self):
        self.assertGreaterEqual(REPORT["n"], 2000)

    def test_zero_oracle_disagreements(self):
        self.assertEqual(REPORT["disagreements"], 0)
        self.assertEqual(REPORT["denies"], 0)

    def test_every_code_sole_at_least_20(self):
        for code in L.FINDING_CODES:
            with self.subTest(code=code):
                self.assertGreaterEqual(REPORT["sole"][code], 20)

    def test_all_verdicts_reached(self):
        self.assertEqual(set(REPORT["verdicts"]), {"HEALTHY", "HOLD", "ESCALATE"})

    def test_corpus_is_deterministic(self):
        self.assertEqual(corpus.build()[:50], STATEMENTS[:50])


class SelfChecks(unittest.TestCase):
    def test_break_oracle_alone_is_seen(self):
        saved = dict(O.ORDER)
        try:
            O.ORDER.update({"unsupported": 1, "assumed": 0})
            rep = corpus.compare(STATEMENTS[:500], L.check_bytes, O.judge)
        finally:
            O.ORDER.clear()
            O.ORDER.update(saved)
        self.assertGreater(rep["disagreements"], 0)
        self.assertEqual(corpus.compare(STATEMENTS[:100], L.check_bytes, O.judge)["disagreements"], 0)

    def test_break_gate_alone_is_seen(self):
        saved = L.license_label
        try:
            L.license_label = lambda s: "conditionally_licensed" if "assumed" in s else (
                "not_licensed" if "unsupported" in s else "licensed")
            rep = corpus.compare(STATEMENTS[:500], L.check_bytes, O.judge)
        finally:
            L.license_label = saved
        self.assertGreater(rep["disagreements"], 0)
        self.assertEqual(corpus.compare(STATEMENTS[:100], L.check_bytes, O.judge)["disagreements"], 0)


if __name__ == "__main__":
    unittest.main()
