"""demo.py output must equal the committed transcript.md, in-process and through a real run."""

import os
import subprocess
import sys
import unittest

import demo

HERE = os.path.dirname(os.path.abspath(__file__))


class Demo(unittest.TestCase):
    def test_transcript_matches_in_process(self):
        with open(os.path.join(HERE, "transcript.md"), "rb") as handle:
            self.assertEqual(demo.transcript().encode("ascii"), handle.read())

    def test_transcript_matches_real_run_twice(self):
        with open(os.path.join(HERE, "transcript.md"), "rb") as handle:
            want = handle.read()
        for _ in range(2):
            out = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")], capture_output=True,
                                 cwd=HERE, timeout=60, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")).stdout
            self.assertEqual(out, want)


if __name__ == "__main__":
    unittest.main()
