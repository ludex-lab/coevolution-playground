import os
import sys
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import corpus  # noqa: E402


class Corpus(unittest.TestCase):
    def test_seeded_corpus(self):
        s = corpus.run()
        self.assertGreaterEqual(s["regimes"], 3000)
        for k, v in s["cover"].items():
            self.assertGreaterEqual(v, 20, k)
        self.assertLess(Fraction(s["false_healthy"], s["healthy"]), Fraction(1, 100))
        self.assertEqual(s["disagree"], 0)


if __name__ == "__main__":
    unittest.main()
