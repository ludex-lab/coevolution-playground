"""Write the commit-2 result files for mb-firefly-timing-sync into a new output folder.

Usage: python3 -I -B run_experiment.py --out NEW_EMPTY_FOLDER
Uses the locked seeds. Exit 2 on a denied output path or bad arguments.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import firefly_sim  # noqa: E402

if __name__ == "__main__":
    sys.exit(firefly_sim.main())
