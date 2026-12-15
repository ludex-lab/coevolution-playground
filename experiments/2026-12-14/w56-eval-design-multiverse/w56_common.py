import json, os, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FX = os.path.join(HERE, "fixtures")
QUICK = os.environ.get("W56_MUTANT_RUN") == "1"


def cli(path, argv=None, timeout=60):
    cmd = [sys.executable, "-B", os.path.join(HERE, "proto.py")] + (argv if argv is not None else ["check", path])
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return r.returncode, r.stdout, r.stderr


def cases():
    with open(os.path.join(FX, "cases.json")) as fh:
        return json.load(fh)
