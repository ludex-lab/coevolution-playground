"""demo.py output is byte-equal to transcript.md."""
import os, subprocess, sys, unittest
from w56_common import HERE


class TestDemo(unittest.TestCase):
    def test_transcript(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")], capture_output=True, timeout=120)
        with open(os.path.join(HERE, "transcript.md"), "rb") as fh:
            self.assertEqual(r.stdout, fh.read())
        self.assertEqual(r.stderr, b"")


if __name__ == "__main__":
    unittest.main()
